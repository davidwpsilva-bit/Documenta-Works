#!/usr/bin/env bash
set -euo pipefail

if [[ $# != 2 ]]; then
    echo 'Uso: bash build.sh documenta-works-installer-0.7.5.zip diretorio-de-saida' >&2
    exit 2
fi

source_dir=$(cd "$(dirname "$0")" && pwd)
version="${VERSION:-0.7.5}"
backend_version="${BACKEND_VERSION:-$version}"
company_name="${COMPANY_NAME:-Dati Tecnologia}"
electron_version=45.4.1
python_version=3.12.10
bundle=$(realpath "$1")
mkdir -p "$2"
output=$(realpath "$2")
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
cd "$work"

sign_cmd="${SIGN_CMD:-}"
if [[ -z "$sign_cmd" && ( -n "${SIGN_PFX:-}" || -n "${SIGN_CUSTOM_CMD:-}" ) ]]; then
    sign_cmd="bash \"$source_dir/sign-file.sh\""
fi

electron_archive="electron-v$electron_version-win32-x64.zip"
electron_release="https://github.com/electron/electron/releases/download/v$electron_version"
curl --fail --silent --show-error --location --retry 2 --remote-name "$electron_release/$electron_archive"
curl --fail --silent --show-error --location --retry 2 --remote-name "$electron_release/SHASUMS256.txt"
awk -v archive="$electron_archive" '$2 == archive || $2 == "*" archive { print $1, " " archive }' SHASUMS256.txt | sha256sum --check -
unzip -q "$electron_archive" -d app
mv app/electron.exe 'app/Documenta Works.exe'
mv app/resources/default_app.asar .
mkdir app/resources/app app/resources/python
cp "$source_dir/main.cjs" "$source_dir/package.json" app/resources/app/
cp "$source_dir/desktop-updates.cjs" app/resources/app/
cp "$source_dir/../assets/"documenta-works.{png,ico} app/resources/app/

python_archive="python-$python_version-embed-amd64.zip"
curl --fail --silent --show-error --location --retry 2 --remote-name "https://www.python.org/ftp/python/$python_version/$python_archive"
unzip -q "$python_archive" -d app/resources/python
printf 'python312.zip\n.\nLib/site-packages\nimport site\n' > app/resources/python/python312._pth

wheel="documenta_works-$backend_version-py3-none-any.whl"
unzip -p "$bundle" "documenta-works-installer-$backend_version/wheels/$wheel" > "$wheel"
python3 -m pip --isolated install --disable-pip-version-check --only-binary=:all: \
    --platform win_amd64 --python-version 3.12 --implementation cp --abi cp312 \
    --target app/resources/python/Lib/site-packages "./$wheel" \
    'colorama>=0.3.4' 'pywin32>=310' 'pywin32-ctypes>=0.2.0' 'win32-setctime>=1.0.0' 'pypdf==7.1.1'

if [[ -n "$sign_cmd" && "${SIGN_UNSIGNED_PYTHON_BINARIES:-1}" != "0" ]]; then
    while IFS= read -r -d '' bin_file; do
        if command -v osslsigncode >/dev/null 2>&1 && osslsigncode verify -in "$bin_file" >/dev/null 2>&1; then
            continue
        fi
        eval "$sign_cmd \"\$bin_file\""
    done < <(find app/resources/python/Lib/site-packages -type f \( -iname '*.pyd' -o -iname '*.dll' \) -print0)
fi

(cd app && zip -q -3 -r ../app.zip . -x '*/__pycache__/*' '*/__pycache__' '*.pyc')

nsis_args=(
    "-DVERSION=$version"
    "-DCOMPANY_NAME=$company_name"
    "-DAPP_ARCHIVE=$work/app.zip"
    "-DOUTPUT=$output/Documenta-Works-$version-Windows-x64.exe"
)
if [[ -n "$sign_cmd" ]]; then
    nsis_args+=("-DSIGN_CMD=$sign_cmd")
fi

makensis "${nsis_args[@]}" "$source_dir/installer.nsi"
(cd "$output" && sha256sum "Documenta-Works-$version-Windows-x64.exe" > "Documenta-Works-$version-Windows-x64.exe.sha256")
