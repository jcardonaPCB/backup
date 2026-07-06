OTEL_GATEWAY_RELEASE ?= otel-gateway
OTEL_AGENT_RELEASE   ?= otel-agent
OTEL_NAMESPACE       ?= bq-monitoring
OTEL_CHART_VERSION   ?= 0.102.0

.PHONY: otel-repo otel-install otel-upgrade otel-uninstall \
        otel-status otel-logs-gateway otel-logs-agent \
        otel-port-forward otel-test-span otel-validate

# ── Helm repo ─────────────────────────────────────────────────────────────────

otel-repo:
	helm repo add open-telemetry https://open-telemetry.github.io/opentelemetry-helm-charts
	helm repo update

# ── Install / Upgrade ─────────────────────────────────────────────────────────

otel-install: otel-repo
	kubectl create namespace $(OTEL_NAMESPACE) --dry-run=client -o yaml | kubectl apply -f -
	helm upgrade --install $(OTEL_GATEWAY_RELEASE) open-telemetry/opentelemetry-collector \
	  --namespace $(OTEL_NAMESPACE) \
	  --values manifests/otel-collector/gateway-values.yaml \
	  --wait --timeout 3m
	helm upgrade --install $(OTEL_AGENT_RELEASE) open-telemetry/opentelemetry-collector \
	  --namespace $(OTEL_NAMESPACE) \
	  --values manifests/otel-collector/agent-values.yaml \
	  --wait --timeout 3m

otel-upgrade:
	helm upgrade $(OTEL_GATEWAY_RELEASE) open-telemetry/opentelemetry-collector \
	  --namespace $(OTEL_NAMESPACE) \
	  --values manifests/otel-collector/gateway-values.yaml \
	  --wait --timeout 3m
	helm upgrade $(OTEL_AGENT_RELEASE) open-telemetry/opentelemetry-collector \
	  --namespace $(OTEL_NAMESPACE) \
	  --values manifests/otel-collector/agent-values.yaml \
	  --wait --timeout 3m

otel-uninstall:
	helm uninstall $(OTEL_GATEWAY_RELEASE) --namespace $(OTEL_NAMESPACE) || true
	helm uninstall $(OTEL_AGENT_RELEASE) --namespace $(OTEL_NAMESPACE) || true

# ── Observability ─────────────────────────────────────────────────────────────

otel-status:
	kubectl get pods,svc,daemonset,deployment \
	  -n $(OTEL_NAMESPACE) \
	  -l "app.kubernetes.io/name=opentelemetry-collector"

otel-logs-gateway:
	kubectl logs -n $(OTEL_NAMESPACE) \
	  -l "app.kubernetes.io/instance=$(OTEL_GATEWAY_RELEASE)" \
	  --follow --tail=100

otel-logs-agent:
	kubectl logs -n $(OTEL_NAMESPACE) \
	  -l "app.kubernetes.io/instance=$(OTEL_AGENT_RELEASE)" \
	  --follow --tail=100

# ── Validation ────────────────────────────────────────────────────────────────

# Port-forwards the gateway OTLP gRPC endpoint to localhost:4317
otel-port-forward:
	kubectl port-forward -n $(OTEL_NAMESPACE) \
	  svc/$(OTEL_GATEWAY_RELEASE)-opentelemetry-collector 4317:4317

# Sends a minimal test span to confirm the pipeline is alive.
# Requires grpcurl: https://github.com/fullstorydev/grpcurl
otel-test-span:
	@echo "Sending test span to localhost:4317 (run 'make otel-port-forward' first)..."
	grpcurl -plaintext \
	  -proto /dev/stdin \
	  -d '{}' \
	  localhost:4317 \
	  opentelemetry.proto.collector.trace.v1.TraceService/Export 2>/dev/null || \
	  echo "  → grpcurl not found; use 'make otel-logs-gateway' and look for OTLP connections"

# Confirms k8sattributes is enriching spans with bloo.tenant_id
otel-validate:
	@echo "=== Gateway pods ==="
	kubectl get pods -n $(OTEL_NAMESPACE) \
	  -l "app.kubernetes.io/instance=$(OTEL_GATEWAY_RELEASE)" \
	  -o wide
	@echo ""
	@echo "=== Agent pods ==="
	kubectl get pods -n $(OTEL_NAMESPACE) \
	  -l "app.kubernetes.io/instance=$(OTEL_AGENT_RELEASE)" \
	  -o wide
	@echo ""
	@echo "=== Recent gateway log (tenant_id attribute check) ==="
	kubectl logs -n $(OTEL_NAMESPACE) \
	  -l "app.kubernetes.io/instance=$(OTEL_GATEWAY_RELEASE)" \
	  --tail=200 | grep -i "tenant\|bloo\|spark" | head -20 || echo "  (no matches yet — submit a Spark job first)"

# ── Apply Prometheus recording rules (requires Prometheus Operator) ───────────

apply-rules:
	kubectl apply -f manifests/otel-collector/prometheus-rules.yaml
