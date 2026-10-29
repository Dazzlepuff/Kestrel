#!/bin/sh
# Run from a checked-out repository on the Ubuntu VM. Never changes networking.
set -eu
cd "$(dirname "$0")/.."
test -f .env || python3 scripts/configure_deployment.py
docker compose config --quiet
docker compose build --pull web
docker compose up --no-build -d --wait --wait-timeout 120
docker compose ps
