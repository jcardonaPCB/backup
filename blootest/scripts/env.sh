#!/usr/bin/env bash
# =============================================================================
# env.sh — Set up PATH for bloo-test scripts on Windows (Git Bash / MSYS2)
# =============================================================================
# Source this file at the top of any script that needs k3d, helm, kubectl:
#   source "$(dirname "$0")/env.sh"
#
# Adds winget-installed k3d and helm to PATH so they can be called by name.
# Safe to source multiple times (idempotent).
# =============================================================================

# WinGet installs packages here on Windows
WINGET_PKGS="$USERPROFILE/AppData/Local/Microsoft/WinGet/Packages"

K3D_DIR="${WINGET_PKGS}/k3d.k3d_Microsoft.Winget.Source_8wekyb3d8bbwe"
HELM_DIR="${WINGET_PKGS}/Helm.Helm_Microsoft.Winget.Source_8wekyb3d8bbwe/windows-amd64"

# Convert Windows paths to MSYS2 paths if needed
to_unix() {
  echo "$1" | sed 's|\\|/|g' | sed 's|^\([A-Za-z]\):|/\L\1|'
}

K3D_UNIX=$(to_unix "$K3D_DIR")
HELM_UNIX=$(to_unix "$HELM_DIR")

# Add to PATH if directories exist
if [[ -d "$K3D_UNIX" ]] && [[ ":$PATH:" != *":$K3D_UNIX:"* ]]; then
  export PATH="$K3D_UNIX:$PATH"
fi

if [[ -d "$HELM_UNIX" ]] && [[ ":$PATH:" != *":$HELM_UNIX:"* ]]; then
  export PATH="$HELM_UNIX:$PATH"
fi

# Also handle the case where tools were installed via other methods
# (Chocolatey, manual install, WSL2, etc.) — just ensure they're available
for tool in k3d helm kubectl; do
  if ! command -v "$tool" &>/dev/null; then
    # Try common Windows installation paths
    for dir in \
      "/c/Program Files/k3d" \
      "/c/Program Files/Helm" \
      "/c/ProgramData/chocolatey/bin" \
      "/c/Users/$USER/scoop/shims"; do
      if [[ -f "$dir/$tool.exe" ]]; then
        export PATH="$dir:$PATH"
        break
      fi
    done
  fi
done

# ── Fix kubeconfig for k3d on Windows ────────────────────────────────────────
# k3d generates kubeconfig with server: https://host.docker.internal:PORT
# On Windows, host.docker.internal may resolve to the LAN IP which Windows
# Firewall blocks. Patch it to use 127.0.0.1 instead (loopback always works).
BLOO_KUBECONFIG="${TMPDIR:-/tmp}/bloo-test-kubeconfig.yaml"
if command -v k3d &>/dev/null; then
  if k3d cluster list 2>/dev/null | grep -q "blooquality-test"; then
    k3d kubeconfig get blooquality-test 2>/dev/null \
      | sed 's|server: https://host.docker.internal:|server: https://127.0.0.1:|' \
      > "${BLOO_KUBECONFIG}" 2>/dev/null
    export KUBECONFIG="${BLOO_KUBECONFIG}"
  fi
fi
