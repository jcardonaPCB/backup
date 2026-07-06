#!/usr/bin/env bash
# =============================================================================
# port-forward.sh — Forward service ports to localhost (fallback for NodePort)
# =============================================================================
# Purpose : k3d's NodePort + port-mapping in k3d-config.yaml should make
#           services accessible on localhost automatically. This script is a
#           fallback if NodePort routing isn't working, or to forward extra
#           ports (Spark UI, Prometheus, etc.) that are not in k3d-config.yaml.
#
# Services forwarded:
#   localhost:8081  → blooquality-api  REST API
#   localhost:9000  → blooquality-api  Prometheus metrics
#   localhost:8082  → catalog          REST
#   localhost:18080 → keycloak         HTTP
#   localhost:4040  → Spark driver UI  (ephemeral — only while job is running)
#   localhost:5432  → PostgreSQL       (for direct psql access)
#
# Usage:
#   ./scripts/port-forward.sh      # runs in foreground, Ctrl+C stops all
# =============================================================================
set -euo pipefail

NAMESPACE="${NAMESPACE:-bloo-test}"

log() { echo "[port-forward] $*"; }

# Track background PIDs to clean up on exit
PIDS=()

cleanup() {
  log "Stopping port-forwards..."
  for pid in "${PIDS[@]}"; do
    kill "$pid" 2>/dev/null || true
  done
  log "Done."
}
trap cleanup EXIT INT TERM

forward() {
  local name="$1" resource="$2" ports="$3"
  log "Forwarding ${name}: ${ports}"
  kubectl port-forward "${resource}" ${ports} -n "${NAMESPACE}" &>/dev/null &
  PIDS+=($!)
}

log "Starting port-forwards for namespace '${NAMESPACE}'..."
echo ""

forward "blooquality-api REST" "service/blooquality-api-host" "8081:8080"
forward "blooquality-api metrics" "service/blooquality-api-host" "9000:9000"

# Catalog
forward "catalog" "service/catalog" "8082:8080"

# Keycloak
forward "keycloak" "service/keycloak" "18080:18080"

# PostgreSQL (for direct DB access with psql or DBeaver)
forward "postgresql" "service/postgresql" "5432:5432"

# Spark driver UI (best-effort — only works while a job is running)
SPARK_DRIVER=$(kubectl get pod -n "${NAMESPACE}" -l spark-role=driver -o jsonpath='{.items[0].metadata.name}' 2>/dev/null || true)
if [[ -n "$SPARK_DRIVER" ]]; then
  forward "Spark driver UI" "pod/${SPARK_DRIVER}" "4040:4040"
  log "Spark UI: http://localhost:4040"
else
  log "(no Spark driver running — 4040 not forwarded)"
fi

echo ""
echo "Port-forwards active:"
echo "  http://localhost:8081           blooquality-api REST"
echo "  http://localhost:9000/q/metrics blooquality-api Prometheus"
echo "  http://localhost:8082           catalog"
echo "  http://localhost:18080          Keycloak  (admin: see .env.test)"
echo "  localhost:5432                  PostgreSQL (user: blooquality)"
echo ""
echo "Press Ctrl+C to stop all port-forwards."
echo ""

# Wait indefinitely
wait
