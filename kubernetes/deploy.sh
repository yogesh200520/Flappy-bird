#!/usr/bin/env bash
# Deploy the whole app with plain manifests.
#   ./kubernetes/deploy.sh          deploy / update
#   ./kubernetes/deploy.sh delete   remove everything (including the database volume)
set -euo pipefail
cd "$(dirname "$0")/.."

if [ "${1:-}" = "delete" ]; then
  kubectl delete namespace flappy-bird --ignore-not-found
  exit 0
fi

./kubernetes/create-secrets.sh
set -a; . ./.env; set +a
export DOCKERHUB_USER="${DOCKERHUB_USER:-flappy}" IMAGE_TAG="${IMAGE_TAG:-latest}"

kubectl apply -f kubernetes/configmap.yaml -f kubernetes/postgres-init-configmap.yaml
kubectl apply -f kubernetes/postgres-pvc.yaml -f kubernetes/postgres.yaml
kubectl -n flappy-bird rollout status deployment/postgres --timeout=180s

for f in backend frontend; do
  envsubst '${DOCKERHUB_USER} ${IMAGE_TAG}' < "kubernetes/$f.yaml" | kubectl apply -f -
done
kubectl -n flappy-bird rollout status deployment/backend --timeout=180s
kubectl -n flappy-bird rollout status deployment/frontend --timeout=180s

echo
kubectl -n flappy-bird get pods,svc
echo "Open the game:  http://<node-ip>:30300   (minikube: minikube service frontend -n flappy-bird --url)"
