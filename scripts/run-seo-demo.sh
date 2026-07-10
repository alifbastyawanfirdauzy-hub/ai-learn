#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."
source .venv/bin/activate

python -m app.main learn \
  --topic "Technical SEO untuk audit dan perbaikan website" \
  --level "beginner-to-intermediate" \
  --rounds 5
