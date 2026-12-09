#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
export PYTHONPATH="$PWD/src"
exec /home/davidwp/smart-folder-acp/.venv/bin/python -m smart_folder.organizer_web --port 8878 "$@"
