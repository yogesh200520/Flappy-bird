#!/usr/bin/env bash
# Usage:
#   ./database/backup.sh backup  [file.sql]    dump the Docker Compose database
#   ./database/backup.sh restore  file.sql     restore a dump into it
set -euo pipefail

cd "$(dirname "$0")/.."
set -a; . ./.env; set +a

action="${1:-}"
file="${2:-database/backup-$(date +%Y%m%d-%H%M%S).sql}"

case "$action" in
  backup)
    docker compose exec -T db pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB" > "$file"
    echo "Backup written to $file"
    ;;
  restore)
    [ -f "${2:-}" ] || { echo "restore needs an existing .sql file"; exit 1; }
    docker compose exec -T db psql -U "$POSTGRES_USER" "$POSTGRES_DB" < "$2"
    echo "Restored $2"
    ;;
  *)
    echo "Usage: $0 backup [file] | restore file"; exit 1
    ;;
esac
