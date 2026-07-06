#!/usr/bin/env bash
# =============================================================================
# patch-api.sh — Apply post-Helm patches to the blooquality-api deployment
# =============================================================================
# Purpose : The API chart template doesn't support:
#             1. GCP Service Account JSON volume mount (needed for Google SDK)
#             2. K8s Secret envFrom injection (DB password, JWT secret)
#           This script applies strategic merge patches to add both after every
#           helm install/upgrade. It's idempotent — safe to run multiple times.
#
# Called by:
#   - scripts/setup.sh (phase_deploy)
#   - Makefile deploy-api target
# =============================================================================
set -euo pipefail

NAMESPACE="${NAMESPACE:-bloo-test}"

echo "[patch-api] Applying GCP SA volume + secrets patch to blooquality-api..."

kubectl patch deployment blooquality-api -n "${NAMESPACE}" \
  --type=strategic-merge-patch \
  -p '{
  "spec": {
    "template": {
      "spec": {
        "volumes": [
          {
            "name": "gcp-sa",
            "secret": { "secretName": "gcp-sa-key" }
          }
        ],
        "containers": [
          {
            "name": "blooquality-api",
            "envFrom": [
              { "secretRef": { "name": "api-db-secret" } }
            ],
            "env": [
              {
                "name": "GOOGLE_APPLICATION_CREDENTIALS",
                "value": "/etc/gcp/sa.json"
              }
            ],
            "volumeMounts": [
              {
                "name": "gcp-sa",
                "mountPath": "/etc/gcp",
                "readOnly": true
              }
            ]
          }
        ]
      }
    }
  }
}'

echo "[patch-api] Patch applied."
