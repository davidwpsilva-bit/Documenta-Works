#!/usr/bin/env bash
set -euo pipefail

# Assina um binário PE (.exe, .dll, .pyd) via Authenticode SHA-256 + timestamp RFC 3161.
# Modos suportados:
#   1) SIGN_PFX=/caminho/cert.pfx (+ SIGN_PFX_PASSWORD ou SIGN_PFX_PASSWORD_FILE) via osslsigncode
#   2) SIGN_CUSTOM_CMD='meu-assinador' (recebe o caminho do arquivo como argumento final)

if [[ $# -ne 1 ]]; then
    echo "Uso: $0 <caminho-do-binario>" >&2
    exit 2
fi

target=$1
if [[ ! -f "$target" ]]; then
    echo "Arquivo não encontrado para assinatura: $target" >&2
    exit 2
fi

timestamp_url="${SIGN_TIMESTAMP_URL:-http://timestamp.acs.microsoft.com}"

if [[ -n "${SIGN_CUSTOM_CMD:-}" ]]; then
    # Executa comando externo fornecido pelo operador (ex.: wrapper HSM/KMS)
    eval "$SIGN_CUSTOM_CMD \"\$target\""
    exit 0
fi

if [[ -z "${SIGN_PFX:-}" ]]; then
    echo "Defina SIGN_PFX (certificado .pfx/.p12) ou SIGN_CUSTOM_CMD para assinar." >&2
    exit 2
fi

if [[ ! -f "$SIGN_PFX" ]]; then
    echo "Certificado PFX não encontrado: $SIGN_PFX" >&2
    exit 2
fi

if ! command -v osslsigncode >/dev/null 2>&1; then
    echo "osslsigncode não encontrado no PATH. Instale com: sudo apt install osslsigncode" >&2
    exit 1
fi

pass_args=()
if [[ -n "${SIGN_PFX_PASSWORD_FILE:-}" ]]; then
    if [[ ! -f "$SIGN_PFX_PASSWORD_FILE" ]]; then
        echo "Arquivo de senha SIGN_PFX_PASSWORD_FILE não encontrado." >&2
        exit 2
    fi
    pass_args=(-readpass "$SIGN_PFX_PASSWORD_FILE")
elif [[ -n "${SIGN_PFX_PASSWORD:-}" ]]; then
    pass_file=$(mktemp)
    chmod 600 "$pass_file"
    trap 'rm -f -- "$pass_file" "${signed_tmp:-}"' EXIT
    printf '%s' "$SIGN_PFX_PASSWORD" > "$pass_file"
    pass_args=(-readpass "$pass_file")
else
    trap 'rm -f -- "${signed_tmp:-}"' EXIT
fi

signed_tmp=$(mktemp "${target}.signed.XXXXXX")
rm -f "$signed_tmp"

osslsigncode sign \
    -pkcs12 "$SIGN_PFX" \
    "${pass_args[@]}" \
    -h sha256 \
    -n "Documenta Works" \
    -i "https://github.com/davidwpsilva-bit/Documenta-Works" \
    -ts "$timestamp_url" \
    -in "$target" \
    -out "$signed_tmp"

mv -f "$signed_tmp" "$target"
