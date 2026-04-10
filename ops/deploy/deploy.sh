#!/usr/bin/env bash
set -euo pipefail

docker compose -f ops/deploy/compose.prod.yml pull
docker compose -f ops/deploy/compose.prod.yml up -d
