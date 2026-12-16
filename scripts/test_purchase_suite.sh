#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

export PYTHONPATH="$PWD/src"

uv run --frozen --python 3.12 pytest \
  tests/test_purchase_rules.py \
  tests/test_purchase_config.py \
  tests/test_purchase_policy.py \
  tests/test_purchase_auth_api.py \
  tests/test_purchase_integration.py \
  tests/test_purchase_history.py \
  --run-purchase-live -q --tb=short
