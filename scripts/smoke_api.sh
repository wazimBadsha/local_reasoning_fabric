#!/usr/bin/env bash
set -euo pipefail
curl -fsS http://127.0.0.1:8000/health | python3 -m json.tool
curl -fsS http://127.0.0.1:8000/v1/decide \
  -H 'content-type: application/json' \
  -d '{"task":"Should ACME be approved?","context":"Insurance expired; policy requires current insurance.","evidence":[{"id":"insurance-expired"},{"id":"insurance-required"}],"risk_score":90}' \
  | python3 -m json.tool
