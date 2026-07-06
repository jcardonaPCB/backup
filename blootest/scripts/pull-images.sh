#!/usr/bin/env bash
# =============================================================================
# pull-images.sh — Sync service images from GCP Artifact Registry into k3d.
#
# Reads current image tags from bloo-gitops/services/*/values-dev.yaml,
# pulls from Artifact Registry, re-tags to registry.localhost:5000/...:test,
# and imports into the running k3d cluster via `k3d image import`.
#
# No manifest changes needed — the local registry tag matches what all
# manifests already reference, and imagePullPolicy: IfNotPresent uses the
# imported image without reaching the registry.
#
# Usage:
#   ./scripts/pull-images.sh all           # pull all 5 services
#   ./scripts/pull-images.sh spark         # diagnosis + profiling + remediation
#   ./scripts/pull-images.sh diagnosis
#   ./scripts/pull-images.sh profiling
#   ./scripts/pull-images.sh remediation
#   ./scripts/pull-images.sh api
#   ./scripts/pull-images.sh catalog
#
# Overrides:
#   GITOPS_DIR=../bloo-gitops   path to bloo-gitops checkout
#   CLUSTER_NAME=blooquality-test
# =============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
GITOPS_DIR="${GITOPS_DIR:-${ROOT_DIR}/../bloo-gitops}"
CLUSTER_NAME="${CLUSTER_NAME:-blooquality-test}"
REGISTRY="${REGISTRY:-registry.localhost:5000}"
IMAGE_TAG="${IMAGE_TAG:-test}"

API_VALUES="${GITOPS_DIR}/services/blooquality-api/values-dev.yaml"
RULEMAKER_VALUES="${GITOPS_DIR}/services/blooquality-rulemaker/values-dev.yaml"

# ── Preflight ────────────────────────────────────────────────────────────────
if [[ ! -f "${API_VALUES}" ]]; then
  echo "[pull] ERROR: bloo-gitops not found at ${GITOPS_DIR}"
  echo "  Set GITOPS_DIR or clone bloo-gitops alongside blootest."
  exit 1
fi

if ! k3d cluster list 2>/dev/null | grep -q "${CLUSTER_NAME}"; then
  echo "[pull] ERROR: k3d cluster '${CLUSTER_NAME}' is not running."
  echo "  Start it with: make setup"
  exit 1
fi

# ── Read tags from gitops ────────────────────────────────────────────────────
# Extracts value of a YAML key (first match, strips quotes and whitespace)
yaml_val() {
  grep -E "^\s+${1}:|^${1}:" "$2" | head -1 | sed 's/.*: *//' | tr -d '"'
}

AR_API_IMAGE=$(yaml_val "name" "$API_VALUES")
AR_API_TAG=$(yaml_val "tag" "$API_VALUES")

AR_CATALOG_IMAGE=$(yaml_val "name" "$RULEMAKER_VALUES")
AR_CATALOG_TAG=$(yaml_val "tag" "$RULEMAKER_VALUES")

AR_DIAGNOSIS_IMAGE=$(yaml_val "JOBS_DIAGNOSIS_IMAGE" "$API_VALUES")
AR_DIAGNOSIS_TAG=$(yaml_val "JOBS_DIAGNOSIS_TAG" "$API_VALUES")

AR_PROFILING_IMAGE=$(yaml_val "JOBS_PROFILING_IMAGE" "$API_VALUES")
AR_PROFILING_TAG=$(yaml_val "JOBS_PROFILING_TAG" "$API_VALUES")

AR_REMEDIATION_IMAGE=$(yaml_val "JOBS_REMEDIATION_IMAGE" "$API_VALUES")
AR_REMEDIATION_TAG=$(yaml_val "JOBS_REMEDIATION_TAG" "$API_VALUES")

# ── Auth ─────────────────────────────────────────────────────────────────────
echo "[pull] Configuring Docker credentials for us-east1-docker.pkg.dev..."
gcloud auth configure-docker us-east1-docker.pkg.dev --quiet

# ── Pull + retag + import ────────────────────────────────────────────────────
# Pull AR image, retag to local registry alias, import into k3d containerd.
# Pods use imagePullPolicy: IfNotPresent so they pick up the imported image
# without touching the registry at runtime.
import_from_ar() {
  local svc="$1"
  local ar_full="$2"     # us-east1-docker.pkg.dev/.../image:tag
  local local_tag="$3"   # registry.localhost:5000/image:test

  echo ""
  echo "── ${svc} ───────────────────────────────────────────────────────"
  echo "  source : ${ar_full}"
  echo "  local  : ${local_tag}"

  docker pull "${ar_full}"
  docker tag  "${ar_full}" "${local_tag}"
  k3d image import "${local_tag}" -c "${CLUSTER_NAME}"

  echo "[pull] ✓ ${svc} → ${local_tag}"
}

# ── Targets ──────────────────────────────────────────────────────────────────
pull_diagnosis() {
  import_from_ar "diagnosis" \
    "${AR_DIAGNOSIS_IMAGE}:${AR_DIAGNOSIS_TAG}" \
    "${REGISTRY}/blooquality-diagnosis:${IMAGE_TAG}"
}

pull_profiling() {
  import_from_ar "profiling" \
    "${AR_PROFILING_IMAGE}:${AR_PROFILING_TAG}" \
    "${REGISTRY}/blooquality-profiling:${IMAGE_TAG}"
}

pull_remediation() {
  import_from_ar "remediation" \
    "${AR_REMEDIATION_IMAGE}:${AR_REMEDIATION_TAG}" \
    "${REGISTRY}/blooquality-remediation:${IMAGE_TAG}"
}

pull_api() {
  import_from_ar "api" \
    "${AR_API_IMAGE}:${AR_API_TAG}" \
    "${REGISTRY}/blooquality-api:${IMAGE_TAG}"
}

pull_catalog() {
  import_from_ar "catalog" \
    "${AR_CATALOG_IMAGE}:${AR_CATALOG_TAG}" \
    "${REGISTRY}/blooquality-catalog:${IMAGE_TAG}"
}

TARGET="${1:-all}"

echo ""
echo "[pull] Artifact Registry → k3d  (gitops: bloo-gitops/services/*/values-dev.yaml)"
echo ""

case "${TARGET}" in
  diagnosis)   pull_diagnosis ;;
  profiling)   pull_profiling ;;
  remediation) pull_remediation ;;
  api)         pull_api ;;
  catalog)     pull_catalog ;;
  spark)
    pull_diagnosis
    pull_profiling
    pull_remediation
    ;;
  all)
    pull_api
    pull_catalog
    pull_diagnosis
    pull_profiling
    pull_remediation
    ;;
  *)
    echo "[pull] ERROR: Unknown target '${TARGET}'."
    echo "  Valid: all spark diagnosis profiling remediation api catalog"
    exit 1
    ;;
esac

echo ""
echo "[pull] All done. Tags synced from gitops:"
echo "  api         ${AR_API_IMAGE}:${AR_API_TAG}"
echo "  catalog     ${AR_CATALOG_IMAGE}:${AR_CATALOG_TAG}"
echo "  diagnosis   ${AR_DIAGNOSIS_IMAGE}:${AR_DIAGNOSIS_TAG}"
echo "  profiling   ${AR_PROFILING_IMAGE}:${AR_PROFILING_TAG}"
echo "  remediation ${AR_REMEDIATION_IMAGE}:${AR_REMEDIATION_TAG}"
echo ""
echo "  Next: make submit-diagnosis / make submit-profiling / make submit-remediation"
