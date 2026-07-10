#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip wheel
python -m pip install -r requirements.txt

if [[ "${INSTALL_HERMES_LIBRARY:-false}" == "true" ]]; then
  python -m pip install -r requirements-hermes.txt
fi

cp -n .env.example .env || true
mkdir -p data workspace

echo
echo "Instalasi selesai."
echo "1. Edit .env"
echo "2. source .venv/bin/activate"
echo "3. python -m app.main doctor"
