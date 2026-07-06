# =============================================================================
# Blooquality bloo-test — Makefile
# =============================================================================
# Single entry point for managing the local K8s test environment.
# Run `make help` to see all available targets.
#
# Prerequisites: Docker Desktop, k3d, kubectl, helm, bash
# Config: copy .env.test.example → .env.test and fill in values before setup
# =============================================================================

SHELL := /bin/bash
.ONESHELL:

# Set up PATH for k3d, helm (winget-installed on Windows)
export PATH := $(shell bash -c 'source scripts/env.sh 2>/dev/null; echo "$$PATH"')

# Load .env.test if it exists (exported so scripts can also use these vars)
ifneq (,$(wildcard .env.test))
  include .env.test
  export
endif

CLUSTER_NAME  := blooquality-test
NAMESPACE     := bloo-test
REGISTRY      := registry.localhost:5000
IMAGE_TAG     ?= test

# Relative paths to each service (from test_box/)
API_DIR         := ../blooquality-api-j
CATALOG_DIR     := ../blooquality-catalog
PROFILING_DIR   := ../blooquality-profiling
DIAGNOSIS_DIR   := ../blooquality-diagnosis
REMEDIATION_DIR := ../blooquality-remediation
MONITORING_DIR  := ../bloo-monitoring

.PHONY: help setup teardown build build-api build-catalog build-profiling \
        build-diagnosis build-remediation deploy deploy-api deploy-catalog \
        status logs port-forward smoke-test restart-api restart-catalog \
        submit-profiling submit-diagnosis submit-remediation \
        pull pull-spark pull-api pull-catalog pull-diagnosis pull-profiling pull-remediation \
        build-monitoring deploy-monitoring import-monitoring

# ── DEFAULT TARGET ────────────────────────────────────────────────────────────
.DEFAULT_GOAL := help

help: ## Show this help message
	@echo ""
	@echo "  Blooquality bloo-test — Local K8s Environment"
	@echo "  =============================================="
	@echo ""
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) \
		| awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-22s\033[0m %s\n", $$1, $$2}'
	@echo ""
	@echo "  First time:  make setup"
	@echo "  Day-to-day:  make status | make logs | make port-forward"
	@echo "  Rebuild one: make build-api && make restart-api"
	@echo ""

# ── CLUSTER LIFECYCLE ─────────────────────────────────────────────────────────
setup: ## Bootstrap the full cluster (first-time setup, ~10 min)
	@bash scripts/setup.sh

teardown: ## Destroy the k3d cluster and all associated resources
	@bash scripts/teardown.sh

# ── IMAGE BUILDS (from source) ────────────────────────────────────────────────
build: ## Build ALL service images from source and import into k3d
	@bash scripts/build-images.sh all

build-api: ## Build blooquality-api image from source
	@bash scripts/build-images.sh api

build-catalog: ## Build blooquality-catalog image from source
	@bash scripts/build-images.sh catalog

build-profiling: ## Build blooquality-profiling Spark image from source
	@bash scripts/build-images.sh profiling

build-diagnosis: ## Build blooquality-diagnosis Spark image from source
	@bash scripts/build-images.sh diagnosis

build-remediation: ## Build blooquality-remediation Spark image from source
	@bash scripts/build-images.sh remediation

# ── IMAGE PULLS (from Artifact Registry via bloo-gitops tags) ─────────────────
pull: ## Pull ALL images from Artifact Registry (tags from bloo-gitops/values-dev.yaml)
	@bash scripts/pull-images.sh all

pull-spark: ## Pull diagnosis + profiling + remediation from Artifact Registry
	@bash scripts/pull-images.sh spark

pull-api: ## Pull blooquality-api image from Artifact Registry (gitops tag)
	@bash scripts/pull-images.sh api

pull-catalog: ## Pull blooquality-catalog (rulemaker) image from Artifact Registry
	@bash scripts/pull-images.sh catalog

pull-diagnosis: ## Pull blooquality-diagnosis Spark image from Artifact Registry
	@bash scripts/pull-images.sh diagnosis

pull-profiling: ## Pull blooquality-profiling Spark image from Artifact Registry
	@bash scripts/pull-images.sh profiling

pull-remediation: ## Pull blooquality-remediation Spark image from Artifact Registry
	@bash scripts/pull-images.sh remediation

# ── DEPLOYMENTS ───────────────────────────────────────────────────────────────
deploy: ## Deploy all services (assumes images already built)
	@bash scripts/setup.sh deploy-only

deploy-api: ## Re-deploy only the API (helm upgrade + re-apply patches)
	@helm upgrade blooquality-api $(API_DIR)/chart \
		-f values-test/api-values-test.yaml \
		-n $(NAMESPACE) \
		--set image.tag=$(IMAGE_TAG) \
		--reuse-values
	@bash scripts/patch-api.sh
	@kubectl apply -f manifests/api-nodeport-service.yaml -n $(NAMESPACE)

deploy-catalog: ## Re-deploy only the catalog service
	@kubectl apply -f manifests/catalog/ -n $(NAMESPACE)

# ── ROLLING RESTARTS ──────────────────────────────────────────────────────────
restart-api: ## Force rolling restart of the API deployment
	@kubectl rollout restart deployment/blooquality-api -n $(NAMESPACE)
	@kubectl rollout status deployment/blooquality-api -n $(NAMESPACE)

restart-catalog: ## Force rolling restart of the catalog deployment
	@kubectl rollout restart deployment/catalog -n $(NAMESPACE)
	@kubectl rollout status deployment/catalog -n $(NAMESPACE)

# ── SPARK JOBS ────────────────────────────────────────────────────────────────
deploy-llm: ## Deploy Ollama LLM server (ml namespace) inside k3d — run once after setup
	@kubectl apply -f manifests/llm/ml-namespace.yaml
	@kubectl apply -f manifests/llm/deployment.yaml
	@kubectl apply -f manifests/llm/service.yaml
	@echo "Waiting for Ollama pod to be ready (may take 60s on first pull)..."
	@kubectl wait pod --for=condition=Ready -l app=gemma4-e2b -n ml --timeout=180s
	@echo "Ollama ready. Run: make pull-llm-model"

pull-llm-model: ## Pull gemma4:e2b model into the running Ollama pod
	@kubectl exec -n ml \
		$$(kubectl get pod -n ml -l app=gemma4-e2b -o jsonpath='{.items[0].metadata.name}') \
		-- ollama pull gemma4:e2b

list-sources: ## Show available bq_internal.source rows for the demo tenant (use one as --source_id)
	@kubectl exec -it -n $(NAMESPACE) \
		$$(kubectl get pod -n $(NAMESPACE) -l app=postgresql -o jsonpath='{.items[0].metadata.name}') \
		-- psql -U blooquality -d blooquality \
		-c "SELECT id, name, source_table FROM bq_internal.source LIMIT 20;"

blooinfra-alias: ## Create blooinfra namespace + etcd alias so etcd.blooinfra.svc resolves inside k3d
	@kubectl apply -f manifests/blooinfra-etcd-alias.yaml
	@echo "etcd.blooinfra.svc → etcd.bloo-test.svc.cluster.local"

submit-profiling: ## Submit a test profiling SparkApplication for tenant=demo
	@kubectl apply -f manifests/spark-jobs/profiling-spark-app.yaml -n $(NAMESPACE)
	@echo "SparkApplication submitted. Watch: kubectl get sparkapplication -n $(NAMESPACE) -w"

submit-diagnosis: ## Submit a test diagnosis SparkApplication for tenant=demo
	@kubectl apply -f manifests/spark-jobs/diagnosis-spark-app.yaml -n $(NAMESPACE)
	@echo "SparkApplication submitted. Watch: kubectl get sparkapplication -n $(NAMESPACE) -w"

submit-remediation: ## Submit a test remediation SparkApplication for tenant=demo
	@kubectl apply -f manifests/spark-jobs/remediation-spark-app.yaml -n $(NAMESPACE)
	@echo "SparkApplication submitted. Watch: kubectl get sparkapplication -n $(NAMESPACE) -w"

# ── OBSERVABILITY ─────────────────────────────────────────────────────────────
status: ## Show pod status, recent events, and image versions
	@echo ""
	@echo "=== Pods ==="
	@kubectl get pods -n $(NAMESPACE) -o wide
	@echo ""
	@echo "=== Services ==="
	@kubectl get svc -n $(NAMESPACE)
	@echo ""
	@echo "=== SparkApplications ==="
	@kubectl get sparkapplication -n $(NAMESPACE) 2>/dev/null || echo "  (no spark jobs)"
	@echo ""
	@echo "=== Recent Events (warnings only) ==="
	@kubectl get events -n $(NAMESPACE) --field-selector type=Warning --sort-by='.lastTimestamp' 2>/dev/null | tail -10 || true

logs: ## Tail logs from all running pods (Ctrl+C to stop)
	@kubectl logs -n $(NAMESPACE) -l app.kubernetes.io/part-of=blooquality --all-containers --follow --max-log-requests=10 2>/dev/null \
		|| kubectl logs -n $(NAMESPACE) --selector="app in (blooquality-api,catalog)" --follow

logs-api: ## Tail logs from blooquality-api only
	@kubectl logs -n $(NAMESPACE) -l app=blooquality-api --follow --tail=100

logs-catalog: ## Tail logs from catalog only
	@kubectl logs -n $(NAMESPACE) -l app=catalog --follow --tail=100

port-forward: ## Forward all service ports to localhost (runs in foreground, Ctrl+C to stop)
	@bash scripts/port-forward.sh

# ── SMOKE TESTS ───────────────────────────────────────────────────────────────
smoke-test: ## Run basic HTTP smoke tests against all services
	@bash -c ' \
		set -e; \
		echo "[smoke] API health..."; \
		curl -sf http://localhost:8081/q/health | python3 -m json.tool || (echo "FAIL: API not healthy" && exit 1); \
		echo "[smoke] Catalog health..."; \
		curl -sf http://localhost:8082/ > /dev/null && echo "OK" || (echo "FAIL: catalog unreachable" && exit 1); \
		echo "[smoke] Keycloak realm..."; \
		curl -sf http://localhost:18080/realms/BlooDev > /dev/null && echo "OK" || (echo "FAIL: Keycloak BlooDev realm not found" && exit 1); \
		echo ""; \
		echo "All smoke tests passed."; \
	'

# ── BLOO-MONITORING ───────────────────────────────────────────────────────────
build-monitoring: ## Build all bloo-monitoring images (cost-scraper, token-engine, token-api)
	@$(MAKE) -C $(MONITORING_DIR) build TAG=$(IMAGE_TAG)

import-monitoring: ## Import bloo-monitoring images into k3d
	@$(MAKE) -C $(MONITORING_DIR) import TAG=$(IMAGE_TAG) K3D_CLUSTER=$(CLUSTER_NAME)

deploy-monitoring: ## Apply bloo-monitoring K8s manifests
	@$(MAKE) -C $(MONITORING_DIR) apply NAMESPACE=$(NAMESPACE)

# ── UTILITIES ─────────────────────────────────────────────────────────────────
shell-api: ## Open a shell in the running API pod
	@kubectl exec -it -n $(NAMESPACE) \
		$(shell kubectl get pod -n $(NAMESPACE) -l app=blooquality-api -o jsonpath='{.items[0].metadata.name}') \
		-- /bin/bash

shell-db: ## Open a psql session to the local PostgreSQL
	@kubectl exec -it -n $(NAMESPACE) \
		$(shell kubectl get pod -n $(NAMESPACE) -l app=postgresql -o jsonpath='{.items[0].metadata.name}') \
		-- psql -U blooquality -d blooquality

etcdctl: ## Run etcdctl command inside etcd pod. Usage: make etcdctl CMD="get /blooquality --prefix"
	@kubectl exec -it -n $(NAMESPACE) \
		$(shell kubectl get pod -n $(NAMESPACE) -l app.kubernetes.io/name=etcd -o jsonpath='{.items[0].metadata.name}') \
		-- etcdctl $(CMD)
