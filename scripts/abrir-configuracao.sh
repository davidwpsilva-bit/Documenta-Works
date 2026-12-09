#!/usr/bin/env bash
set -euo pipefail
launcher="$HOME/.local/bin/documenta-works"
if [[ ! -x "$launcher" ]]; then
  printf '%s\n' 'Instale primeiro com bash install.sh --web.'
  exit 1
fi
exec "$launcher" setup-web
