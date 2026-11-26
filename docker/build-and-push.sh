#!/usr/bin/env bash
# Build both images and (optionally) push them to Docker Hub.
#   DOCKERHUB_USER=myuser ./docker/build-and-push.sh [tag] [--push]
set -euo pipefail
cd "$(dirname "$0")/.."

user="${DOCKERHUB_USER:?export DOCKERHUB_USER=<your docker hub username>}"
tag="${1:-latest}"

docker build -f docker/Dockerfile.backend  -t "$user/flappy-backend:$tag"  .
docker build -f docker/Dockerfile.frontend -t "$user/flappy-frontend:$tag" .

if [ "${2:-}" = "--push" ]; then
  docker push "$user/flappy-backend:$tag"
  docker push "$user/flappy-frontend:$tag"
fi
