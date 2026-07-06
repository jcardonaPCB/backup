#!/usr/bin/env bash
# =============================================================================
# setup.sh — Blooquality bloo-test cluster bootstrap
# =============================================================================
# Purpose : Creates or resumes the k3d cluster, deploys all infrastructure
#           (PostgreSQL, etcd, Keycloak, Spark Operator) and all Blooquality
#           services (API, catalog). Idempotent: re-running skips already-done
#           steps without errors.
#
# Prerequisites:
#   - Docker Desktop running (WSL2 backend recommended on Windows)
#   - .env.test exists (copy from .env.test.example and fill in values)
#   - Tools: k3d (>=5.7), kubectl, helm (>=3.12)
#   - GOOGLE_APPLICATION_CREDENTIALS_JSON_PATH points to a valid SA key JSON
#
# Runtime: ~8–12 minutes on first run (image pulls + Spark Operator init)
#          ~2–3 minutes on subsequent runs (skips existing resources)
#
# Usage:
#   ./scripts/setup.sh           # full setup
#   ./scripts/setup.sh deploy-only  # skip cluster/infra, redeploy services only
# =============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"

# ── Set up PATH for k3d, helm on Windows (Git Bash / MSYS2) ──────────────────
# shellcheck disable=SC1091
source "${SCRIPT_DIR}/env.sh"

# ── Load .env.test ────────────────────────────────────────────────────────────
ENV_FILE="${ROOT_DIR}/.env.test"
if [[ ! -f "$ENV_FILE" ]]; then
  echo ""
  echo "ERROR: .env.test not found."
  echo "  Copy the template and fill in your values:"
  echo "    cp .env.test.example .env.test"
  echo ""
  exit 1
fi
# shellcheck disable=SC1090
set -a; source "$ENV_FILE"; set +a

# ── Defaults ──────────────────────────────────────────────────────────────────
CLUSTER_NAME="${CLUSTER_NAME:-blooquality-test}"
NAMESPACE="${NAMESPACE:-bloo-test}"
REGISTRY="${REGISTRY_HOST:-registry.localhost}:${REGISTRY_PORT:-5000}"
IMAGE_TAG="${IMAGE_TAG:-test}"

MODE="${1:-full}"   # full | deploy-only

# ── Helpers ───────────────────────────────────────────────────────────────────
log()  { echo "[setup] $*"; }
step() { echo ""; echo "══════════════════════════════════════════════════════"; echo " $*"; echo "══════════════════════════════════════════════════════"; }
ok()   { echo "[setup] ✓ $*"; }
warn() { echo "[setup] ⚠  $*"; }

check_tool() {
  if ! command -v "$1" &>/dev/null; then
    echo ""
    echo "ERROR: '$1' not found. Install it and re-run."
    case "$1" in
      k3d)      echo "  https://k3d.io/#installation" ;;
      kubectl)  echo "  https://kubernetes.io/docs/tasks/tools/" ;;
      helm)     echo "  https://helm.sh/docs/intro/install/" ;;
    esac
    exit 1
  fi
}

wait_for_pods() {
  local label="$1" ns="${2:-$NAMESPACE}" timeout="${3:-180s}"
  log "Waiting for pods ($label) to be Ready (timeout ${timeout})..."
  kubectl wait pod \
    --for=condition=Ready \
    --selector="$label" \
    -n "$ns" \
    --timeout="$timeout"
}

helm_install_or_upgrade() {
  local name="$1" chart="$2"
  shift 2
  if helm status "$name" -n "$NAMESPACE" &>/dev/null; then
    log "helm: upgrading $name..."
    helm upgrade "$name" "$chart" -n "$NAMESPACE" "$@"
  else
    log "helm: installing $name..."
    helm install  "$name" "$chart" -n "$NAMESPACE" "$@"
  fi
}

# ── Validate required vars ────────────────────────────────────────────────────
validate_env() {
  local missing=()
  [[ -z "${POSTGRES_PASSWORD:-}"                   ]] && missing+=("POSTGRES_PASSWORD")
  [[ -z "${KEYCLOAK_ADMIN_PASSWORD:-}"             ]] && missing+=("KEYCLOAK_ADMIN_PASSWORD")
  [[ -z "${SANDBOX_JWT_SECRET:-}"                  ]] && missing+=("SANDBOX_JWT_SECRET")
  [[ -z "${GOOGLE_APPLICATION_CREDENTIALS_JSON_PATH:-}" ]] && missing+=("GOOGLE_APPLICATION_CREDENTIALS_JSON_PATH")
  if [[ ${#missing[@]} -gt 0 ]]; then
    echo ""
    echo "ERROR: Required values missing in .env.test:"
    for v in "${missing[@]}"; do echo "  - $v"; done
    echo ""
    echo "Edit .env.test and fill in all required values."
    exit 1
  fi
  if [[ ! -f "${GOOGLE_APPLICATION_CREDENTIALS_JSON_PATH}" ]]; then
    echo ""
    echo "ERROR: GCP service account key not found at:"
    echo "  ${GOOGLE_APPLICATION_CREDENTIALS_JSON_PATH}"
    echo ""
    echo "Update GOOGLE_APPLICATION_CREDENTIALS_JSON_PATH in .env.test"
    exit 1
  fi
}

# =============================================================================
# PHASE 1 — Cluster + Registry
# =============================================================================
phase_cluster() {
  step "Phase 1: k3d cluster"

  check_tool k3d
  check_tool kubectl
  check_tool helm

  if k3d cluster list | grep -q "^${CLUSTER_NAME}"; then
    ok "Cluster '${CLUSTER_NAME}' already exists — skipping creation"
    # Make sure kubeconfig is updated
    k3d kubeconfig merge "${CLUSTER_NAME}" --kubeconfig-switch-context > /dev/null
  else
    log "Creating k3d cluster '${CLUSTER_NAME}'..."
    k3d cluster create --config "${ROOT_DIR}/k3d-config.yaml"
    ok "Cluster created"
  fi

  # Fix kubeconfig: on Windows, host.docker.internal resolves to LAN IP which
  # Windows Firewall may block. Patch to 127.0.0.1 (loopback always accessible).
  BLOO_KUBECONFIG="${TMPDIR:-/tmp}/bloo-test-kubeconfig.yaml"
  k3d kubeconfig get "${CLUSTER_NAME}" 2>/dev/null \
    | sed 's|server: https://host.docker.internal:|server: https://127.0.0.1:|' \
    > "${BLOO_KUBECONFIG}"
  export KUBECONFIG="${BLOO_KUBECONFIG}"
  log "Kubeconfig written to ${BLOO_KUBECONFIG} (patched for 127.0.0.1)"

  kubectl cluster-info
  log "Cluster nodes:"
  kubectl get nodes
}

# =============================================================================
# PHASE 2 — Namespace + Helm repos
# =============================================================================
phase_namespace() {
  step "Phase 2: Namespace + Helm repos"

  kubectl apply -f "${ROOT_DIR}/manifests/namespace.yaml"
  ok "Namespace '${NAMESPACE}' ready"

  # Add Helm repos (idempotent)
  helm repo add bitnami https://charts.bitnami.com/bitnami --force-update
  helm repo add spark-operator https://kubeflow.github.io/spark-operator --force-update
  helm repo update
  ok "Helm repos updated"
}

# =============================================================================
# PHASE 3 — Secrets
# =============================================================================
phase_secrets() {
  step "Phase 3: Kubernetes Secrets"

  # GCP Service Account JSON
  if kubectl get secret gcp-sa-key -n "${NAMESPACE}" &>/dev/null; then
    warn "Secret 'gcp-sa-key' already exists — skipping (delete it to recreate)"
  else
    kubectl create secret generic gcp-sa-key \
      --from-file=sa.json="${GOOGLE_APPLICATION_CREDENTIALS_JSON_PATH}" \
      -n "${NAMESPACE}"
    ok "Secret 'gcp-sa-key' created"
  fi

  # GCP environment variables (project, region, bucket)
  if kubectl get secret gcp-env -n "${NAMESPACE}" &>/dev/null; then
    kubectl delete secret gcp-env -n "${NAMESPACE}"
  fi
  kubectl create secret generic gcp-env \
    --from-literal=GCP_PROJECT="${GCP_PROJECT:-bloodev-proci}" \
    --from-literal=GCP_REGION="${GCP_REGION:-us-east1}" \
    --from-literal=GCP_CLUSTER_NAME="${GCP_CLUSTER_NAME:-bloo-test}" \
    --from-literal=GCP_BUCKET_NAME="${GCP_BUCKET_NAME:-internal-infrab}" \
    -n "${NAMESPACE}"
  ok "Secret 'gcp-env' created"

  # API database password secret
  if kubectl get secret api-db-secret -n "${NAMESPACE}" &>/dev/null; then
    kubectl delete secret api-db-secret -n "${NAMESPACE}"
  fi
  kubectl create secret generic api-db-secret \
    --from-literal=QUARKUS_DATASOURCE_PASSWORD="${POSTGRES_PASSWORD}" \
    --from-literal=SANDBOX_JWT_SECRET="${SANDBOX_JWT_SECRET}" \
    -n "${NAMESPACE}"
  ok "Secret 'api-db-secret' created"

  # Catalog secrets
  if kubectl get secret catalog-secrets -n "${NAMESPACE}" &>/dev/null; then
    kubectl delete secret catalog-secrets -n "${NAMESPACE}"
  fi
  kubectl create secret generic catalog-secrets \
    --from-literal=TENANT_DB_PASS="${POSTGRES_PASSWORD}" \
    --from-literal=DATABASE_URL="postgresql://blooquality:${POSTGRES_PASSWORD}@postgresql.${NAMESPACE}.svc.cluster.local:5432/blooquality" \
    --from-literal=GCS_BUCKET_NAME="${GCP_BUCKET_NAME:-internal-infrab}" \
    -n "${NAMESPACE}"
  ok "Secret 'catalog-secrets' created"
}

# =============================================================================
# PHASE 4 — Infrastructure: PostgreSQL, etcd, Keycloak
# =============================================================================
phase_infra() {
  step "Phase 4: Infrastructure (PostgreSQL, etcd, Keycloak)"

  # ── PostgreSQL 17 ───────────────────────────────────────────────────────────
  # Using standalone manifest (official postgres:17 image) because bitnami/postgresql
  # images were removed from Docker Hub. The Secret must exist before the StatefulSet.
  log "Deploying PostgreSQL 17..."
  if kubectl get secret postgresql -n "${NAMESPACE}" &>/dev/null; then
    warn "Secret 'postgresql' already exists — skipping"
  else
    kubectl create secret generic postgresql \
      --from-literal=password="${POSTGRES_PASSWORD}" \
      -n "${NAMESPACE}"
    ok "Secret 'postgresql' created"
  fi
  kubectl apply -f "${ROOT_DIR}/manifests/postgresql-standalone.yaml"
  kubectl wait pod --for=condition=Ready -l app=postgresql -n "${NAMESPACE}" --timeout=180s
  ok "PostgreSQL 17 ready"

  # ── etcd ────────────────────────────────────────────────────────────────────
  # Using standalone manifest (official quay.io/coreos/etcd image) because
  # bitnami/etcd images were removed from Docker Hub in 2024.
  log "Deploying etcd..."
  kubectl apply -f "${ROOT_DIR}/manifests/etcd-standalone.yaml"
  kubectl wait pod --for=condition=Ready -l app=etcd -n "${NAMESPACE}" --timeout=120s
  ok "etcd ready"

  # ── Keycloak realm ConfigMap ─────────────────────────────────────────────────
  kubectl apply -f "${ROOT_DIR}/manifests/keycloak-realm-configmap.yaml"
  ok "Keycloak realm ConfigMap applied"

  # ── Keycloak ─────────────────────────────────────────────────────────────────
  log "Deploying Keycloak (this takes 2–3 min on first run)..."
  helm_install_or_upgrade keycloak bitnami/keycloak \
    -f "${ROOT_DIR}/helm/keycloak-values.yaml" \
    --set auth.adminPassword="${KEYCLOAK_ADMIN_PASSWORD}" \
    --set externalDatabase.password="${POSTGRES_PASSWORD}" \
    --wait --timeout=300s
  ok "Keycloak ready"

  # ── blooinfra alias: etcd.blooinfra.svc → etcd in bloo-test ─────────────────
  # The API hardcodes ETCD_HOST=etcd.blooinfra.svc for Spark job env vars.
  # This ExternalName Service + namespace makes that name resolve inside k3d.
  log "Creating blooinfra namespace + etcd alias service..."
  kubectl apply -f "${ROOT_DIR}/manifests/blooinfra-etcd-alias.yaml"
  ok "etcd alias ready (etcd.blooinfra.svc → etcd.bloo-test.svc.cluster.local)"

  # ── etcd init: populate tenant config keys ───────────────────────────────────
  log "Populating etcd with tenant configuration..."
  bash "${SCRIPT_DIR}/etcd-init.sh"
  ok "etcd initialized"
}

# =============================================================================
# PHASE 5 — Spark Operator + RBAC
# =============================================================================
phase_spark() {
  step "Phase 5: Spark Operator"

  helm_install_or_upgrade spark-operator spark-operator/spark-operator \
    -f "${ROOT_DIR}/helm/spark-operator-values.yaml" \
    --wait --timeout=120s
  ok "Spark Operator installed"

  # Spark driver RBAC
  kubectl apply -f "${ROOT_DIR}/manifests/spark-rbac.yaml"
  ok "Spark RBAC applied"

  # ── LLM server (Ollama, CPU-only) ────────────────────────────────────────────
  log "Deploying Ollama LLM server in ml namespace..."
  kubectl apply -f "${ROOT_DIR}/manifests/llm/ml-namespace.yaml"
  kubectl apply -f "${ROOT_DIR}/manifests/llm/deployment.yaml"
  kubectl apply -f "${ROOT_DIR}/manifests/llm/service.yaml"
  log "Ollama deployed. Pull the model after setup: make pull-llm-model"
  ok "LLM server manifests applied"
}

# =============================================================================
# PHASE 6 — Build & push service images
# =============================================================================
phase_build() {
  step "Phase 6: Build and push service images"
  bash "${SCRIPT_DIR}/build-images.sh" all
}

# =============================================================================
# PHASE 7 — Deploy Blooquality services
# =============================================================================
phase_deploy() {
  step "Phase 7: Deploy Blooquality services"

  # ── Catalog ──────────────────────────────────────────────────────────────────
  log "Deploying catalog..."
  kubectl apply -f "${ROOT_DIR}/manifests/catalog/" -n "${NAMESPACE}"
  ok "Catalog manifests applied"

  # ── API ──────────────────────────────────────────────────────────────────────
  log "Deploying blooquality-api..."

  API_CHART="${ROOT_DIR}/../blooquality-api-j/chart"
  if [[ ! -d "$API_CHART" ]]; then
    echo "ERROR: API chart not found at ${API_CHART}"
    echo "  Ensure blooquality-api-j is cloned alongside test_box"
    exit 1
  fi

  helm_install_or_upgrade blooquality-api "${API_CHART}" \
    -f "${ROOT_DIR}/values-test/api-values-test.yaml" \
    --set image.name="${REGISTRY}/blooquality-api" \
    --set image.tag="${IMAGE_TAG}" \
    --set "configMap.values.GCP_PROJECT=${GCP_PROJECT:-bloodev-proci}" \
    --set "configMap.values.GCP_REGION=${GCP_REGION:-us-east1}" \
    --set "configMap.values.GCP_BUCKET=${GCP_BUCKET_NAME:-internal-infrab}" \
    --set "configMap.values.GCP_CLUSTER_NAME=${GCP_CLUSTER_NAME:-bloo-test}" \
    --set "configMap.values.GCP_IAMUSER=${GCP_IAMUSER:-}" \
    --set "configMap.values.JOBS_DB_IAM_USER=${JOBS_DB_IAM_USER:-}"

  # ── Patch API deployment to inject GCP SA volume + DB password secret ────────
  bash "${SCRIPT_DIR}/patch-api.sh"
  ok "API deployment patched"

  # ── NodePort service for host access (chart template doesn't support nodePort) ─
  kubectl apply -f "${ROOT_DIR}/manifests/api-nodeport-service.yaml"
  ok "API NodePort service applied"

  # ── Wait for all pods to be ready ────────────────────────────────────────────
  log "Waiting for catalog..."
  kubectl rollout status deployment/catalog -n "${NAMESPACE}" --timeout=180s
  ok "Catalog ready"

  log "Waiting for blooquality-api (JVM startup takes ~60s)..."
  kubectl rollout status deployment/blooquality-api -n "${NAMESPACE}" --timeout=300s
  ok "API ready"
}

# =============================================================================
# PHASE 8 — Smoke tests
# =============================================================================
phase_smoke() {
  step "Phase 8: Smoke tests"

  log "Waiting 5s for service stabilization..."
  sleep 5

  API_URL="http://localhost:8081"
  CATALOG_URL="http://localhost:8082"
  KC_URL="http://localhost:18080"

  local all_ok=true

  log "Testing API health at ${API_URL}/q/health ..."
  if curl -sf "${API_URL}/q/health" | python3 -m json.tool 2>/dev/null; then
    ok "API health check passed"
  else
    warn "API health check FAILED — check: kubectl logs -n ${NAMESPACE} -l app=blooquality-api --tail=50"
    all_ok=false
  fi

  log "Testing catalog at ${CATALOG_URL} ..."
  if curl -sf "${CATALOG_URL}" -o /dev/null; then
    ok "Catalog reachable"
  else
    warn "Catalog FAILED — check: kubectl logs -n ${NAMESPACE} -l app=catalog --tail=50"
    all_ok=false
  fi

  log "Testing Keycloak realm at ${KC_URL}/realms/BlooDev ..."
  if curl -sf "${KC_URL}/realms/BlooDev" -o /dev/null; then
    ok "Keycloak BlooDev realm reachable"
  else
    warn "Keycloak FAILED — check: kubectl logs -n ${NAMESPACE} -l app.kubernetes.io/name=keycloak --tail=50"
    all_ok=false
  fi

  echo ""
  if $all_ok; then
    echo "══════════════════════════════════════════════════════"
    echo " All services are UP!"
    echo ""
    echo "  API:       http://localhost:8081"
    echo "  Catalog:   http://localhost:8082"
    echo "  Keycloak:  http://localhost:18080  (admin: ${KEYCLOAK_ADMIN_USER:-admin} / ${KEYCLOAK_ADMIN_PASSWORD})"
    echo "  Metrics:   http://localhost:9000/q/metrics"
    echo ""
    echo "  Run tests:       make smoke-test"
    echo "  Submit Spark:    make submit-diagnosis"
    echo "  Watch pods:      make status"
    echo "══════════════════════════════════════════════════════"
  else
    echo "══════════════════════════════════════════════════════"
    echo " Setup complete with warnings — some services may still be starting."
    echo " Run 'make status' and 'make logs' to diagnose."
    echo "══════════════════════════════════════════════════════"
  fi
}

# =============================================================================
# MAIN
# =============================================================================
main() {
  echo ""
  echo "╔══════════════════════════════════════════════════════╗"
  echo "║   Blooquality bloo-test — Environment Setup          ║"
  echo "╚══════════════════════════════════════════════════════╝"
  echo ""

  validate_env

  if [[ "$MODE" == "deploy-only" ]]; then
    log "Mode: deploy-only — skipping cluster/infra phases"
    phase_build
    phase_deploy
    phase_smoke
  else
    phase_cluster
    phase_namespace
    phase_secrets
    phase_infra
    phase_spark
    phase_build
    phase_deploy
    phase_smoke
  fi
}

main "$@"
