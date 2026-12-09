#!/usr/bin/env bash
set -euo pipefail
bundle="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
if ! command -v python3 >/dev/null 2>&1; then
  printf '%s\n' 'Python 3.12+ ausente. Solicite instalação pelo canal aprovado da TI.'
  exit 1
fi
exec python3 "$bundle/bootstrap_install.py" "$@"
