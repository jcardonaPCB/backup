#!/usr/bin/env bash
# =============================================================================
# teardown.sh — Destroy the blooquality-test k3d cluster
# =============================================================================
# Purpose : Completely removes the k3d cluster and local registry.
#           All pods, PVCs, secrets, and helm releases are destroyed.
#           The local Docker images in registry.localhost:5000 are also removed.
#
# WARNING : This deletes ALL data in local PostgreSQL, etcd, and Keycloak.
#           Re-running make setup will recreate everything from scratch.
#
# Usage:
#   ./scripts/teardown.sh
#   ./scripts/teardown.sh --force   # skip confirmation prompt
# =============================================================================
set -euo pipefail

CLUSTER_NAME="${CLUSTER_NAME:-blooquality-test}"
FORCE="${1:-}"

if [[ "$FORCE" != "--force" ]]; then
  echo ""
  echo "WARNING: This will DESTROY the k3d cluster '${CLUSTER_NAME}' and all its data."
  echo "  - All PostgreSQL databases"
  echo "  - All etcd keys"
  echo "  - All Keycloak configuration"
  echo "  - All running pods and services"
  echo ""
  read -r -p "Type 'yes' to confirm: " confirm
  if [[ "$confirm" != "yes" ]]; then
    echo "Aborted."
    exit 0
  fi
fi

echo ""
echo "[teardown] Deleting k3d cluster '${CLUSTER_NAME}'..."

if k3d cluster list | grep -q "^${CLUSTER_NAME}"; then
  k3d cluster delete "${CLUSTER_NAME}"
  echo "[teardown] ✓ Cluster deleted"
else
  echo "[teardown] Cluster '${CLUSTER_NAME}' not found — nothing to delete"
fi

# The local registry container is created/managed by k3d and deleted with the cluster.
# If it persists for any reason, clean it up:
if docker ps -a --format '{{.Names}}' | grep -q "^k3d-registry.localhost$"; then
  docker rm -f k3d-registry.localhost
  echo "[teardown] ✓ Registry container removed"
fi

echo ""
echo "[teardown] Done. Run 'make setup' to recreate the environment."
