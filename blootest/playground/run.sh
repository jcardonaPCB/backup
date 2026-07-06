#!/usr/bin/env bash
set -euo pipefail

VENV=/home/jcardonaPCB/Documents/blooquality-diagnosis/.venv
PYTHON="$VENV/bin/python"
PLAYGROUND_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

"$PYTHON" -c "import flask" 2>/dev/null || uv pip install --python "$PYTHON" flask

echo "Iniciando playground en http://localhost:5000"
cd "$PLAYGROUND_DIR" && "$PYTHON" app.py
