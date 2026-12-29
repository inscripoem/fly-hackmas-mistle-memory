#!/usr/bin/env bash
set -euo pipefail

BASE="${1:-http://127.0.0.1:8080}"

echo "== healthz"
curl -fsS "$BASE/healthz"
echo

echo "== tell"
curl -fsS -X POST "$BASE/api/tell" \
  -H 'Content-Type: application/json' \
  -d '{"text":"Ellie wants a Lego set for Christmas."}'
echo

sleep 3

echo "== ask"
curl -fsS -X POST "$BASE/api/ask" \
  -H 'Content-Type: application/json' \
  -d '{"question":"What does Ellie want?"}'
echo

echo "== list"
curl -fsS "$BASE/api/list"
echo
