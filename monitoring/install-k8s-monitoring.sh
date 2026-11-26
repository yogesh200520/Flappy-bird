#!/usr/bin/env bash
# Install Prometheus + Grafana + Loki + Alloy on the current Kubernetes cluster with Helm.
# Needs GRAFANA_ADMIN_PASSWORD in .env.   Usage: ./monitoring/install-k8s-monitoring.sh
set -euo pipefail
cd "$(dirname "$0")/.."
set -a; . ./.env; set +a
: "${GRAFANA_ADMIN_PASSWORD:?Set GRAFANA_ADMIN_PASSWORD in .env}"

helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo add grafana https://grafana.github.io/helm-charts
helm repo update

kubectl create namespace monitoring --dry-run=client -o yaml | kubectl apply -f -

helm upgrade --install monitoring prometheus-community/kube-prometheus-stack -n monitoring \
  -f monitoring/helm-values/kube-prometheus-stack.yaml \
  --set grafana.adminPassword="$GRAFANA_ADMIN_PASSWORD"
helm upgrade --install loki  grafana/loki  -n monitoring -f monitoring/helm-values/loki.yaml
helm upgrade --install alloy grafana/alloy -n monitoring -f monitoring/helm-values/alloy.yaml

# Dashboard: Grafana's sidecar loads ConfigMaps labelled grafana_dashboard=1
kubectl -n monitoring create configmap flappy-dashboard \
  --from-file=flappy-bird.json=monitoring/grafana/dashboards/flappy-bird.json \
  --dry-run=client -o yaml | kubectl apply -f -
kubectl -n monitoring label configmap flappy-dashboard grafana_dashboard=1 --overwrite

echo "Grafana: NodePort 30301 (user: admin). Enable app metrics with:"
echo "  helm upgrade flappy helm/flappy-bird -n flappy-bird --reuse-values --set serviceMonitor.enabled=true"
