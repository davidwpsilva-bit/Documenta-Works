#!/usr/bin/env bash
set -euo pipefail

here=$(cd "$(dirname "$(readlink -f "$0")")" && pwd)
if [[ -x "$here/app/documenta-works" ]]; then
    app_dir="$here/app"
elif [[ -x "$here/opt/documenta-works/documenta-works" ]]; then
    app_dir="$here/opt/documenta-works"
else
    app_dir="$here"
fi
bin="$app_dir/documenta-works"

# Enrich PATH for GUI launches (Nautilus/AppImage/.desktop don't source ~/.bashrc)
append_path_if_dir() {
    local d="$1"
    if [[ -d "$d" && ":$PATH:" != *":$d:"* ]]; then
        PATH="$d:$PATH"
    fi
}

if [[ -n "${HOME:-}" ]]; then
    for d in \
        "$HOME/.local/bin" \
        "$HOME/bin" \
        "$HOME/.claude/local" \
        "$HOME/.volta/bin" \
        "$HOME/.fnm/current/bin" \
        "$HOME/.local/share/fnm/current/bin" \
        "$HOME/.asdf/shims" \
        "$HOME/.local/share/mise/shims" \
        "$HOME/.mise/shims" \
        "$HOME/.npm-global/bin" \
        "$HOME/.local/share/pnpm" \
        "$HOME/.yarn/bin" \
        "$HOME/.bun/bin" \
        "$HOME/.cargo/bin" \
        "$HOME/.nix-profile/bin" \
        "/home/linuxbrew/.linuxbrew/bin" \
        "/snap/bin" \
        "/usr/local/bin"; do
        append_path_if_dir "$d"
    done
    nvm_root="${NVM_DIR:-$HOME/.nvm}"
    if [[ -d "$nvm_root/versions/node" ]]; then
        latest_nvm=$(ls -1v "$nvm_root/versions/node" 2>/dev/null | tail -n 1 || true)
        if [[ -n "$latest_nvm" ]]; then
            append_path_if_dir "$nvm_root/versions/node/$latest_nvm/bin"
        fi
    fi
fi
export PATH

extra_args=()
has_no_sandbox=0
for arg in "$@"; do
    if [[ "$arg" == "--no-sandbox" ]]; then
        has_no_sandbox=1
        break
    fi
done

if [[ "$has_no_sandbox" == "0" ]]; then
    if [[ "${DOCUMENTA_NO_SANDBOX:-0}" == "1" ]]; then
        extra_args+=(--no-sandbox)
    else
        suid_ok=0
        if [[ -u "$app_dir/chrome-sandbox" ]] && [[ "$(stat -c '%u' "$app_dir/chrome-sandbox" 2>/dev/null || echo 1)" == "0" ]]; then
            suid_ok=1
        fi
        if [[ "$suid_ok" == "0" ]]; then
            userns_restricted=0
            if [[ -r /proc/sys/kernel/apparmor_restrict_unprivileged_userns ]] && [[ "$(cat /proc/sys/kernel/apparmor_restrict_unprivileged_userns 2>/dev/null || echo 0)" == "1" ]]; then
                userns_restricted=1
            fi
            if [[ "$userns_restricted" == "1" ]] || ! unshare -Ur true >/dev/null 2>&1; then
                extra_args+=(--no-sandbox)
            fi
        fi
    fi
fi

exec "$bin" "${extra_args[@]}" "$@"
