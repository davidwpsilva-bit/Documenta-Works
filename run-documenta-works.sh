#!/usr/bin/env bash
set -euo pipefail
root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
runtime="$root/.venv-agent/bin/python"
action=chat
if [[ "${1:-}" == --check ]]; then action=doctor; shift; fi
if [[ -x "$runtime" ]]; then
  exec "$runtime" -I -m documenta_works.bootstrap "$action" "$@"
fi
if command -v documenta-works >/dev/null 2>&1; then
  exec documenta-works "$action" "$@"
fi
printf '%s\n' 'Documenta Works portátil não instalado. Use o bundle aprovado pela TI e execute setup. Nenhum perfil pessoal foi alterado; agente padrão não será aberto.'
exit 1
