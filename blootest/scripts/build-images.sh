#!/usr/bin/env bash
# =============================================================================
# build-images.sh — Build Blooquality service images and load into k3d
# =============================================================================
# Purpose : Builds Docker images for one or all Blooquality services and
#           imports them directly into the k3d cluster via `k3d image import`.
#           This bypasses the local registry push (registry.localhost:5000 uses
#           HTTP and Docker's default client expects HTTPS — push would fail).
#           Manifests reference registry.localhost:5000/...:test and use
#           imagePullPolicy: IfNotPresent; k3d containerd serves the image.
#
# Usage:
#   ./scripts/build-images.sh all                    # build all 5 services
#   ./scripts/build-images.sh api                    # build blooquality-api only
#   ./scripts/build-images.sh catalog
#   ./scripts/build-images.sh profiling
#   ./scripts/build-images.sh diagnosis
#   ./scripts/build-images.sh remediation
#
# Expected runtime per service:
#   api          : 4–8 min  (Gradle build)
#   catalog      : 1–2 min  (pip install)
#   profiling    : 2–4 min  (pip + spark deps)
#   diagnosis    : 2–4 min  (pip + spark deps)
#   remediation  : 2–4 min  (pip + spark deps)
# =============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"

# Load .env.test if available
ENV_FILE="${ROOT_DIR}/.env.test"
if [[ -f "$ENV_FILE" ]]; then
  # shellcheck disable=SC1090
  set -a; source "$ENV_FILE"; set +a
fi

REGISTRY="${REGISTRY_HOST:-registry.localhost}:${REGISTRY_PORT:-5000}"
IMAGE_TAG="${IMAGE_TAG:-test}"
CLUSTER_NAME="${CLUSTER_NAME:-blooquality-test}"

# Service → {image_name, build_context, dockerfile}
# dockerfile is relative to build_context
declare -A SERVICE_DIRS=(
  [api]="${ROOT_DIR}/../blooquality-api-j"
  [catalog]="${ROOT_DIR}/../blooquality-catalog"
  [profiling]="${ROOT_DIR}/../blooquality-profiling"
  [diagnosis]="${ROOT_DIR}/../blooquality-diagnosis"
  [remediation]="${ROOT_DIR}/../blooquality-remediation"
)

declare -A SERVICE_IMAGES=(
  [api]="blooquality-api"
  [catalog]="blooquality-catalog"
  [profiling]="blooquality-profiling"
  [diagnosis]="blooquality-diagnosis"
  [remediation]="blooquality-remediation"
)

# The API uses a wrapper Dockerfile in the fullstack dir (handles Windows CRLF)
# Fall back to the service's own Dockerfile if not found.
FULLSTACK_DIR="${ROOT_DIR}/../blooquality-fullstack"
declare -A SERVICE_DOCKERFILES=(
  [api]="${FULLSTACK_DIR}/Dockerfile.api"
  [catalog]="Dockerfile"
  [profiling]="Dockerfile"
  [diagnosis]="Dockerfile"
  [remediation]="Dockerfile"
)

build_service() {
  local svc="$1"
  local dir="${SERVICE_DIRS[$svc]:-}"
  local img="${SERVICE_IMAGES[$svc]:-}"
  local dfrel="${SERVICE_DOCKERFILES[$svc]:-Dockerfile}"

  if [[ -z "$dir" ]]; then
    echo "[build] ERROR: Unknown service '$svc'. Valid: api catalog profiling diagnosis remediation"
    exit 1
  fi

  if [[ ! -d "$dir" ]]; then
    echo "[build] ERROR: Service directory not found: ${dir}"
    echo "  Ensure the service repo is cloned alongside test_box"
    exit 1
  fi

  # Resolve dockerfile path
  local dockerfile
  if [[ "$dfrel" == /* ]]; then
    dockerfile="$dfrel"
  else
    dockerfile="${dir}/${dfrel}"
  fi

  if [[ ! -f "$dockerfile" ]]; then
    echo "[build] ERROR: Dockerfile not found: ${dockerfile}"
    exit 1
  fi

  local full_tag="${REGISTRY}/${img}:${IMAGE_TAG}"
  echo ""
  echo "── Building ${svc} ──────────────────────────────────────"
  echo "  context    : ${dir}"
  echo "  dockerfile : ${dockerfile}"
  echo "  tag        : ${full_tag}"
  echo ""

  docker build \
    --file "${dockerfile}" \
    --tag  "${full_tag}" \
    "${dir}"

  echo ""
  echo "── Importing ${svc} into k3d ─────────────────────────────"
  k3d image import "${full_tag}" -c "${CLUSTER_NAME}"

  echo "[build] ✓ ${svc} → ${full_tag}"
}

TARGET="${1:-all}"

if [[ "$TARGET" == "all" ]]; then
  echo "[build] Building all services..."
  for svc in api catalog profiling diagnosis remediation; do
    build_service "$svc"
  done
  echo ""
  echo "[build] All images built and imported into k3d successfully."
else
  build_service "$TARGET"
fi
