#!/usr/bin/env bash
set -euo pipefail

if [[ $# -lt 3 || $# -gt 4 ]]; then
    echo 'Uso: bash build-portable.sh documenta-works_0.7.5_amd64.deb diretorio-python-standalone diretorio-de-saida [appimage-runtime-x86_64]' >&2
    exit 2
fi

source_dir=$(cd "$(dirname "$0")" && pwd)
deb=$(realpath "$1")
standalone_python=$(realpath "$2")
mkdir -p "$3"
output=$(realpath "$3")
appimage_runtime=""
if [[ $# == 4 && -n "$4" ]]; then
    appimage_runtime=$(realpath "$4")
fi

version="0.7.5"
if [[ ! -f "$deb" ]]; then
    echo "Pacote .deb não encontrado: $deb" >&2
    exit 2
fi
if [[ ! -x "$standalone_python/bin/python3.12" ]]; then
    echo "Python 3.12 standalone não encontrado em: $standalone_python/bin/python3.12" >&2
    exit 2
fi

work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT

extracted="$work/deb-extracted"
mkdir -p "$extracted"
dpkg-deb -x "$deb" "$extracted"

bundle_root="$work/Documenta-Works-$version-Linux"
stage="$bundle_root/app"
mkdir -p "$stage"
cp -a "$extracted/opt/documenta-works/." "$stage/"

# Remove SUID bit in portable bundle (non-root extraction cannot retain root ownership)
if [[ -f "$stage/chrome-sandbox" ]]; then
    chmod 0755 "$stage/chrome-sandbox"
fi

# Update Electron wrapper files
cp "$source_dir/../windows/main.cjs" "$stage/resources/app/main.cjs"
cp "$source_dir/../windows/desktop-updates.cjs" "$stage/resources/app/desktop-updates.cjs"
cp "$source_dir/../windows/package.json" "$stage/resources/app/package.json"

# Save site-packages from the verified 0.7.5 release
old_site_packages="$work/site-packages"
mv "$stage/resources/python/site-packages" "$old_site_packages"
rm -rf "$stage/resources/python"
mkdir -p "$stage/resources/python"

# Copy relocatable standalone Python 3.12
cp -a "$standalone_python/bin" "$stage/resources/python/bin"
cp -a "$standalone_python/lib" "$stage/resources/python/lib"

# Trim dev/test/GUI modules unused by Documenta Works to keep bundle compact
rm -rf \
    "$stage/resources/python/bin/2to3"* \
    "$stage/resources/python/bin/idle"* \
    "$stage/resources/python/bin/pydoc"* \
    "$stage/resources/python/bin/python3.12-config" \
    "$stage/resources/python/bin/python3-config" \
    "$stage/resources/python/bin/pip"* \
    "$stage/resources/python/lib/pkgconfig" \
    "$stage/resources/python/lib"/tcl* \
    "$stage/resources/python/lib"/tk* \
    "$stage/resources/python/lib"/libtcl* \
    "$stage/resources/python/lib"/libtk* \
    "$stage/resources/python/lib"/itcl* \
    "$stage/resources/python/lib"/tdbc* \
    "$stage/resources/python/lib"/thread* \
    "$stage/resources/python/lib/python3.12/test" \
    "$stage/resources/python/lib/python3.12/idlelib" \
    "$stage/resources/python/lib/python3.12/tkinter" \
    "$stage/resources/python/lib/python3.12/turtledemo" \
    "$stage/resources/python/lib/python3.12/ensurepip" \
    "$stage/resources/python/lib/python3.12/lib-dynload"/_tkinter*.so \
    "$stage/resources/python/lib/python3.12/site-packages"

# Place verified 0.7.5 site-packages directly into embedded Python's site-packages
mv "$old_site_packages" "$stage/resources/python/lib/python3.12/site-packages"

# Clean root folder: only launcher, optional shortcut helper, README, and app/
install -m 755 "$source_dir/launch-portable.sh" "$bundle_root/Abrir-Documenta-Works.sh"
cat > "$bundle_root/Criar-Atalho-no-Menu.sh" <<'EOF'
#!/usr/bin/env bash
set -euo pipefail

here=$(cd "$(dirname "$(readlink -f "$0")")" && pwd)
apps_dir="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
icons_dir="${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor/256x256/apps"
mkdir -p "$apps_dir" "$icons_dir"
cp "$here/app/resources/app/documenta-works.png" "$icons_dir/documenta-works.png"
cat > "$apps_dir/documenta-works.desktop" <<DESKTOP
[Desktop Entry]
Type=Application
Name=Documenta Works
Exec="$here/Abrir-Documenta-Works.sh" %U
Icon=documenta-works
Terminal=false
Categories=Office;
DESKTOP
chmod 644 "$apps_dir/documenta-works.desktop"
echo "Atalho instalado em $apps_dir/documenta-works.desktop"
EOF
chmod 755 "$bundle_root/Criar-Atalho-no-Menu.sh"

cat > "$bundle_root/LEIA-ME.txt" <<EOF
Documenta Works $version - Linux x86_64 Portátil (com Python 3.12 embutido)

Como abrir:
  - Clique com o botão direito em "Abrir-Documenta-Works.sh" -> "Executar como programa"
  - Ou no terminal: ./Abrir-Documenta-Works.sh

Opcional - criar ícone "Documenta Works" no menu de aplicativos (sem sudo):
  - Execute "Criar-Atalho-no-Menu.sh" uma única vez.

Requisitos mínimos:
  - Linux x86_64 com glibc 2.34+ (Ubuntu 22.04+, Debian 12+, Fedora 35+, RHEL 9+, Arch, Linux Mint 21+, etc.)
  - Bibliotecas padrão de desktop (GTK3, NSS, X11/Wayland)
  - Não exige Python 3.12 instalado no sistema nem pacotes *t64 do Ubuntu 24.04.
EOF

# 1. Build portable .tar.gz archive
tar_name="Documenta-Works-$version-Linux-x86_64.tar.gz"
tar -C "$work" -czf "$work/$tar_name" "Documenta-Works-$version-Linux"
mv "$work/$tar_name" "$output/$tar_name"
(cd "$output" && sha256sum "$tar_name" > "$tar_name.sha256")

# 2. Build portable .AppImage if runtime + mksquashfs are available
if [[ -n "$appimage_runtime" && -f "$appimage_runtime" ]]; then
    appdir="$work/DocumentaWorks.AppDir"
    mkdir -p "$appdir/opt/documenta-works" "$appdir/usr/share/icons/hicolor/256x256/apps"
    cp -a "$stage/." "$appdir/opt/documenta-works/"
    install -m 755 "$source_dir/launch-portable.sh" "$appdir/AppRun"
    cp "$source_dir/../assets/documenta-works.png" "$appdir/documenta-works.png"
    cp "$source_dir/../assets/documenta-works.png" "$appdir/usr/share/icons/hicolor/256x256/apps/documenta-works.png"
    ln -sf documenta-works.png "$appdir/.DirIcon"
    cat > "$appdir/documenta-works.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=Documenta Works
Exec=documenta-works
Icon=documenta-works
Terminal=false
Categories=Office;
EOF

    mksquashfs "$appdir" "$work/app.squashfs" -root-owned -noappend -comp zstd -Xcompression-level 6 -b 256K >/dev/null
    appimage_name="Documenta-Works-$version-Linux-x86_64.AppImage"
    cat "$appimage_runtime" "$work/app.squashfs" > "$work/$appimage_name"
    chmod 755 "$work/$appimage_name"
    mv "$work/$appimage_name" "$output/$appimage_name"
    (cd "$output" && sha256sum "$appimage_name" > "$appimage_name.sha256")
fi

ls -lh "$output"/Documenta-Works-"$version"-Linux-x86_64.*
