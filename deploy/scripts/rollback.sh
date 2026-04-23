#!/bin/bash
# rollback.sh — Roll back one Alembic migration
# Usage: make rollback  OR  ./deploy/scripts/rollback.sh [revision]
set -euo pipefail

REVISION=${1:-"-1"}   # Default: roll back one step

echo "⚠️  Rolling back migration to: ${REVISION}"
read -r -p "Are you sure? (yes/no): " confirm
if [[ "$confirm" != "yes" ]]; then
  echo "Aborted."
  exit 0
fi

# Check current revision
echo "Current revision:"
docker compose exec api alembic current

# Roll back
docker compose exec api alembic downgrade "${REVISION}"
echo "✅ Rollback complete."

# Show new current
echo "New revision:"
docker compose exec api alembic current
