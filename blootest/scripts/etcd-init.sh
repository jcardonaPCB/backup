#!/usr/bin/env bash
# =============================================================================
# etcd-init.sh — Populate etcd with Blooquality tenant configuration
# =============================================================================
# Purpose : Runs etcdctl commands inside the etcd pod to set the tenant
#           config keys that blooquality-api-j and Spark jobs read on startup.
#
# Key schema:
#   /blooquality/config_db/{tenant}   → JSON DB connection for that tenant
#   /blooquality/dashboards/{tenant}  → JSON dashboard URLs for that tenant
#
# Called by setup.sh after etcd is deployed.
# Can be re-run safely (put is idempotent).
# =============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"

ENV_FILE="${ROOT_DIR}/.env.test"
if [[ -f "$ENV_FILE" ]]; then
  # shellcheck disable=SC1090
  set -a; source "$ENV_FILE"; set +a
fi

NAMESPACE="${NAMESPACE:-bloo-test}"
# Postgres 17 runs outside k3d (host-side); pods reach it via host.k3d.internal
PG_HOST="${POSTGRES_HOST:-host.k3d.internal}"
PG_PORT="${POSTGRES_PORT:-5432}"
PG_USER="blooquality"
PG_PASS="${POSTGRES_PASSWORD:-changeme}"

echo "[etcd-init] Finding etcd pod..."
ETCD_POD=$(kubectl get pod -n "${NAMESPACE}" -l app=etcd -o jsonpath='{.items[0].metadata.name}')
if [[ -z "$ETCD_POD" ]]; then
  echo "[etcd-init] ERROR: No etcd pod found in namespace ${NAMESPACE}"
  exit 1
fi
echo "[etcd-init] Using pod: ${ETCD_POD}"

run_etcdctl() {
  # MSYS_NO_PATHCONV=1 prevents MSYS2/Git Bash from converting /blooquality/...
  # keys to Windows paths. KUBECONFIG must be a Windows-native path first so
  # kubectl.exe can still find the file after path conversion is disabled.
  local win_kc
  win_kc=$(cygpath -w "${KUBECONFIG}" 2>/dev/null || echo "${KUBECONFIG}")
  MSYS_NO_PATHCONV=1 KUBECONFIG="${win_kc}" \
    kubectl exec -n "${NAMESPACE}" "${ETCD_POD}" -- \
    /usr/local/bin/etcdctl --endpoints=http://localhost:2379 "$@"
}

echo "[etcd-init] Checking etcd health..."
run_etcdctl endpoint health

echo "[etcd-init] Setting tenant config keys..."

# ── Demo tenant: DB connection ─────────────────────────────────────────────────
run_etcdctl put "/blooquality/config_db/demo" \
  "{\"host\": \"${PG_HOST}\", \"user\": \"${PG_USER}\", \"pass\": \"${PG_PASS}\", \"name\": \"blooquality_demo\", \"port\": ${PG_PORT}}"

# ── Demo tenant: Dashboard references ─────────────────────────────────────────
# These point to the local Superset instance (if you deploy it later).
# For now they are placeholders. The frontend will show no charts in test mode.
run_etcdctl put "/blooquality/dashboards/demo" \
  "{\"profiling\": \"http://localhost:8088/superset/dashboard/profiling/\", \"diagnosis\": \"http://localhost:8088/superset/dashboard/diagnosis/\", \"remediation\": \"http://localhost:8088/superset/dashboard/remediation/\", \"catalog\": \"http://localhost:8088/superset/dashboard/catalog/\", \"glossary\": \"http://localhost:8088/superset/dashboard/glossary/\"}"

echo "[etcd-init] Keys loaded:"
run_etcdctl get "/blooquality" --prefix --keys-only

echo "[etcd-init] Done."
