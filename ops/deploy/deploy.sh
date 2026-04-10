#!/usr/bin/env bash
set -euo pipefail

COMPOSE_FILE="ops/deploy/compose.prod.yml"
HEALTH_URL="${HEALTH_URL:-http://localhost:8000/health/ready}"
HEALTH_TIMEOUT="${HEALTH_TIMEOUT:-90}"

echo "==> Pulling latest images"
docker compose -f "$COMPOSE_FILE" pull

echo "==> Starting stack"
docker compose -f "$COMPOSE_FILE" up -d

echo "==> Waiting for API readiness (timeout: ${HEALTH_TIMEOUT}s)"
deadline=$(( $(date +%s) + HEALTH_TIMEOUT ))
while true; do
  if curl --fail --silent --show-error --max-time 5 "$HEALTH_URL" >/dev/null; then
    echo "==> API is ready"
    break
  fi

  if [ "$(date +%s)" -ge "$deadline" ]; then
    echo "!! API failed to become ready within ${HEALTH_TIMEOUT}s" >&2
    echo "!! Container status:" >&2
    docker compose -f "$COMPOSE_FILE" ps >&2
    echo "!! Last 100 lines of api logs:" >&2
    docker compose -f "$COMPOSE_FILE" logs --tail=100 api >&2 || true
    exit 1
  fi

  sleep 3
done

echo "==> Deployment complete"
docker compose -f "$COMPOSE_FILE" ps
