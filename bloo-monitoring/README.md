# bloo-monitoring

OpenTelemetry-native observability layer for the Blooquality platform.

## What this repo provides

| Component | Location | Purpose |
|---|---|---|
| OTEL Gateway (Helm values) | `manifests/otel-collector/gateway-values.yaml` | Receives OTLP from Spark jobs and API; enriches with k8s metadata; exports to GCP |
| OTEL Agent (Helm values) | `manifests/otel-collector/agent-values.yaml` | DaemonSet per node; collects kubelet CPU/RAM for cost estimation; forwards logs and events |
| Prometheus recording rules | `manifests/otel-collector/prometheus-rules.yaml` | Cost estimation and SLO alerting |
| Python SDK helper | `sdk/python/bloo_telemetry.py` | Copy into each Spark app; provides `init_tracer`, `init_metrics`, `job_span`, `shutdown_telemetry` |

## Quick start

### Prerequisites

- Helm 3.x
- kubectl configured against target cluster
- `bq-monitoring` namespace (created automatically by `make otel-install`)
- Spark Operator installed with `sparkapplications.sparkoperator.k8s.io` CRD

### Install the collector stack

```bash
make otel-install
```

### Verify

```bash
make otel-status       # confirm pods are Running
make otel-logs-gateway # watch for incoming OTLP spans
make otel-validate     # check for bloo.tenant_id enrichment
```

### GCP export (bloodev-proci — active)

The `googlecloud` exporter is enabled in `gateway-values.yaml` targeting project `bloodev-proci`.

To apply to the cluster:

```bash
make otel-upgrade    # or otel-install on first deploy
```

Prerequisites:
- Workload Identity must be configured on the GKE cluster
- The `otel-collector-gateway` KSA must be bound to a GCP SA with:
  - `roles/cloudtrace.agent`
  - `roles/monitoring.metricWriter`
  - `roles/logging.logWriter`

To switch project (e.g. blooprod), update `project:` in `gateway-values.yaml` and re-run `make otel-upgrade`.

### Instrument a Spark job

Copy `sdk/python/bloo_telemetry.py` into the Spark app's source tree and add the OTEL dependencies to `pyproject.toml`:

```toml
dependencies = [
    ...
    "opentelemetry-sdk>=1.25.0",
    "opentelemetry-exporter-otlp-proto-grpc>=1.25.0",
]
```

Set on the pod:
```
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-gateway-opentelemetry-collector.bq-monitoring.svc:4317
```

## Architecture

```
Spark Jobs (bloo-spark NS)  ──OTLP gRPC──►  Gateway Deployment
Blooquality API             ──OTLP gRPC──►  (namespace: bq-monitoring)
                                                    │
                                         k8sattributes enrichment
                                         (bloo.tenant_id, spark.role, ...)
                                                    │
                                 ┌──────────────────┼──────────────────┐
                                 ▼                  ▼                  ▼
                          GCP Cloud Trace   GCP Cloud Monitoring  GCP Cloud Logging

DaemonSet Agent (per node)
  ├── kubeletstats (pod CPU/RAM → cost estimation)
  ├── filelog (bloo-spark + blooquality pod logs)
  └── k8sobjects (SparkApplication events)
       └──OTLP──► Gateway
```

## Cost estimation

Pod-level CPU and RAM metrics flow from the Agent → Gateway → GCP Monitoring as:
- `bloo.pod.cpu.usage` (cores, 15s interval, labelled with `bloo.tenant_id`)
- `bloo.pod.memory.working_set_bytes` (bytes, 15s interval)

GCP Monitoring formula for instantaneous job cost:
```
cpu_cost_usd/s  = bloo.pod.cpu.usage × 0.000011
ram_cost_usd/s  = bloo.pod.memory.working_set_bytes / 1073741824 × 0.0000025
```

Prometheus recording rules (requires Prometheus Operator):
```bash
make apply-rules
```

## Makefile reference

| Target | Description |
|---|---|
| `make otel-install` | Add Helm repo + install Gateway + Agent |
| `make otel-upgrade` | Apply config changes to both releases |
| `make otel-uninstall` | Remove both Helm releases |
| `make otel-status` | Show pods, services, daemonsets |
| `make otel-logs-gateway` | Stream Gateway logs |
| `make otel-logs-agent` | Stream Agent logs |
| `make otel-port-forward` | Forward Gateway OTLP port to localhost:4317 |
| `make otel-validate` | Confirm k8sattributes enrichment is working |
| `make apply-rules` | Apply Prometheus recording rules and alerts |
