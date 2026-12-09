#!/usr/bin/env bash
set -euo pipefail

if [[ $# != 4 ]]; then
    echo 'Uso: bash build.sh documenta_works-0.7.5-py3-none-any.whl electron-v45.4.1-linux-x64.zip SHASUMS256.txt diretorio-de-saida' >&2
    exit 2
fi

source_dir=$(cd "$(dirname "$0")" && pwd)
wheel=$(realpath "$1")
electron=$(realpath "$2")
manifest=$(realpath "$3")
if [[ ${wheel##*/} != documenta_works-0.7.5-py3-none-any.whl ]]; then
    echo 'Use o wheel do Documenta Works 0.7.5.' >&2
    exit 2
fi
mkdir -p "$4"
output=$(realpath "$4")
python=${DOCUMENTA_BUILD_PYTHON:-python3.12}
"$python" -c 'import platform, sys; sys.exit(0 if sys.platform == "linux" and platform.machine() == "x86_64" and sys.version_info[:2] == (3, 12) else "O build requer Python 3.12 em Linux x86_64.")'

expected=$(awk '$2 == "*electron-v45.4.1-linux-x64.zip" || $2 == "electron-v45.4.1-linux-x64.zip" { print $1 }' "$manifest")
printf '%s  %s\n' "$expected" "$electron" | sha256sum --check -

work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
package="$work/package"
app="$package/opt/documenta-works"
mkdir -p "$app" "$package/DEBIAN" "$package/usr/share/applications"
unzip -q "$electron" -d "$app"
mv "$app/electron" "$app/documenta-works"
mv "$app/resources/default_app.asar" "$work/"
chmod 4755 "$app/chrome-sandbox"
mkdir -p "$app/resources/app" "$app/resources/python"
cp "$source_dir/../windows/main.cjs" "$source_dir/../windows/package.json" "$app/resources/app/"
cp "$source_dir/../windows/desktop-updates.cjs" "$app/resources/app/"
cp "$source_dir/../assets/documenta-works.png" "$app/resources/app/"
cp "$source_dir/run.py" "$app/resources/python/"
"$python" -m pip --isolated install --disable-pip-version-check --only-binary=:all: --no-compile \
    --constraint "$source_dir/../agent/requirements.lock" \
    --target "$app/resources/python/site-packages" "$wheel" 'pypdf==7.1.1'
install -m 644 "$source_dir/documenta-works.desktop" "$package/usr/share/applications/"
install -D -m 644 "$source_dir/../assets/documenta-works.png" \
    "$package/usr/share/icons/hicolor/256x256/apps/documenta-works.png"
install -m 644 "$source_dir/control" "$package/DEBIAN/control"

name=documenta-works_0.7.5_amd64.deb
dpkg-deb --root-owner-group -Zzstd -z6 --threads-max=2 --build "$package" "$work/$name"
mv "$work/$name" "$output/$name"
(cd "$output" && sha256sum "$name" > "$name.sha256")
