#!/usr/bin/env bash
# Creates the namespace and the flappy-secrets Secret from your .env file.
# Used by deploy.sh and by the Helm / Argo CD paths (which reuse the same Secret).
set -euo pipefail
cd "$(dirname "$0")/.."

[ -f .env ] || { echo ".env not found. Run: cp .env.example .env and fill in the secrets"; exit 1; }
set -a; . ./.env; set +a
: "${POSTGRES_PASSWORD:?POSTGRES_PASSWORD is empty in .env}"
: "${SECRET_KEY:?SECRET_KEY is empty in .env}"
command -v envsubst >/dev/null || { echo "envsubst missing: sudo apt install -y gettext-base"; exit 1; }

kubectl apply -f kubernetes/namespace.yaml
envsubst '${POSTGRES_PASSWORD} ${SECRET_KEY}' < kubernetes/secret.yaml | kubectl apply -f -
