# Metric Inventory — bloodev-proci

Compares what is **already live** in Cloud Monitoring against what **bloo-monitoring introduces**.
Sources scanned: `blooquality-api-j`, `blooquality-diagnosis`, `bloo-monitoring/manifests`.

---

## 1. Metrics currently live in Cloud Monitoring

### 1a. API — Micrometer → Google Managed Prometheus (`blooquality-api-j`)

| Metric name | Type | Labels | Source | Interval |
|---|---|---|---|---|
| `blooquality_job_started_total` | Counter | `tenant`, `job_type` | `JobService.submitJob()` | on event |
| `blooquality_job_cpu_millicore_seconds_total` | Counter | `tenant`, `job_type` | `SparkJobMetricsCollector` (Metrics API) | 30 s |
| `blooquality_job_memory_mebibyte_seconds_total` | Counter | `tenant`, `job_type` | `SparkJobMetricsCollector` (Metrics API) | 30 s |
| `blooquality_job_completed_total` | Counter | `tenant`, `job_type`, `status` | `SparkJobMetricsCollector` (terminal state) | on event |

Unit notes:
- CPU counter accumulates `millicore × seconds` (not a rate; divide by 1000 × interval to get core-seconds/s)
- Memory counter accumulates `MiB × seconds` (not a rate; divide by 1024² to convert to GiB-seconds)

### 1b. Diagnosis app — Prometheus PushGateway (only when `PROMETHEUS_PUSHGATEWAY_URL` is set)

| Metric name | Type | Labels | Emitted at |
|---|---|---|---|
| `blooquality_stage_duration_seconds` | Gauge | `stage`, `run_id`, `tenant` | each stage end |
| `blooquality_cpu_percent` | Gauge | `stage`, `run_id`, `tenant` | each stage end |
| `blooquality_ram_mb` | Gauge | `stage`, `run_id`, `tenant` | each stage end |
| `blooquality_table_rows_total` | Gauge | `table`, `run_id`, `tenant` | after read |
| `blooquality_checks_executed_total` | Gauge | `check_type`, `run_id`, `tenant` | after scan |
| `blooquality_check_failures_total` | Gauge | `check_type`, `run_id`, `tenant` | after scan |
| `blooquality_job_info` | Gauge (always 1) | `run_id`, `tenant`, `status` | job end |

---

## 2. Metrics bloo-monitoring adds

### 2a. OTEL kubeletstats → GCP Cloud Monitoring
Prefix: `custom.googleapis.com/bloo/`

| OTel metric name | Prometheus name | Type | Labels | Interval |
|---|---|---|---|---|
| `bloo.pod.cpu.usage` | `bloo_pod_cpu_usage` | Gauge (cores) | `bloo_tenant_id`, `bloo_job_type`, `spark_role`, `k8s_pod_name`, `k8s_namespace_name`, `k8s_node_name` | 15 s |
| `bloo.pod.memory.working_set_bytes` | `bloo_pod_memory_working_set_bytes` | Gauge (bytes) | same as above | 15 s |
| `k8s.node.cpu.usage` | `k8s_node_cpu_usage` | Gauge (cores) | `k8s_node_name` | 15 s |
| `k8s.container.cpu.usage` | `k8s_container_cpu_usage` | Gauge (cores) | `container`, `pod`, `namespace` | 15 s |

### 2b. OTEL Prometheus recording rules (requires Prometheus Operator in `bq-monitoring`)

| Derived metric | Expression | Produces |
|---|---|---|
| `bloo:pod:cpu_cost_usd_rate` | `bloo_pod_cpu_usage * 0.000011` | USD/s per pod |
| `bloo:pod:ram_cost_usd_rate` | `bloo_pod_memory_working_set_bytes / 1073741824 * 0.0000025` | USD/s per pod |
| `bloo:job:estimated_cost_usd_10m` | sum of increases over 10m window | USD per job (rolling) |
| `bloo:job:executor_cost_usd_10m` | executor-only subset | USD executors only |

### 2c. OTEL Traces → GCP Cloud Trace (new — no equivalent currently)

Spans emitted from every Spark job with attributes:

| Span name | Key attributes |
|---|---|
| `diagnosis_job` | `bloo.checks_total`, `bloo.checks_passed`, `bloo.checks_failed`, `bloo.duration_s`, `bloo.status`, `bloo.source_count` |
| `profiling_job` | `bloo.record_count`, `bloo.column_count`, `bloo.metrics_count`, `bloo.source_table` |
| `remediation_job` | `bloo.sources_processed`, `bloo.sources_failed`, `bloo.records_total`, `bloo.records_transformed` |

---

## 3. Conflicts and incompatibilities

### CONFLICT 1 — Duplicate cost data (HIGH)

Both these will be live in Cloud Monitoring simultaneously:

| | Old (SparkJobMetricsCollector) | New (kubeletstats) |
|---|---|---|
| **CPU** | `blooquality_job_cpu_millicore_seconds_total` — accumulating counter, millicore-seconds | `bloo_pod_cpu_usage` — instantaneous gauge, cores |
| **RAM** | `blooquality_job_memory_mebibyte_seconds_total` — accumulating counter, MiB-seconds | `bloo_pod_memory_working_set_bytes` — instantaneous gauge, bytes |
| **Source** | Kubernetes Metrics API (`kubectl top` equivalent), 30 s polling | Direct kubelet `/stats/summary`, 15 s |
| **Accuracy** | Lower — Metrics API aggregates over its own scrape window | Higher — real kubelet data, per-container |
| **Labels** | `tenant`, `job_type` | `bloo_tenant_id`, `bloo_job_type`, `spark_role` |

**The old counters use a fundamentally different unit and cannot be joined with the new gauges in the same query.** Any dashboard or alert built on the old metrics will silently diverge from the new kubeletstats data.

**Action required:** Remove `SparkJobMetricsCollector` from `blooquality-api-j` once kubeletstats data is confirmed in Cloud Monitoring. Until then, treat it as legacy.

### CONFLICT 2 — Label name mismatch (MEDIUM)

| Dimension | Old label | New OTel label (Prometheus form) |
|---|---|---|
| Tenant | `tenant` | `bloo_tenant_id` |
| Job type | `job_type` | `bloo_job_type` |
| Job status | `status` | `bloo_status` (span attribute) |

Cross-joining old and new metrics in PromQL/Cloud Monitoring is not possible without label remapping.

### CONFLICT 3 — `bloo:pod:cpu_cost_usd_rate` formula assumes live data

The prometheus recording rule `bloo_pod_cpu_usage * 0.000011` is correct for the kubeletstats gauge (cores → USD/s). However, if you accidentally apply the same formula to the old `blooquality_job_cpu_millicore_seconds_total` counter, you get garbage — it would need `rate(…[1m]) / 1000 * 0.000011` instead.

### CONFLICT 4 — `bloo_tokens_remaining` / `bloo_tokens_allocated` don't exist (LOW)

The `BlooTokenBalanceCritical` alert references these two metrics but no code emits them. The alert will never fire.

---

## 4. Gaps — metrics in bloo-monitoring with no old equivalent

| New capability | How to see it |
|---|---|
| Per-executor vs driver cost split | `spark_role` label on kubeletstats metrics |
| Distributed traces with stage timing | GCP Cloud Trace → `diagnosis_job` / `profiling_job` / `remediation_job` spans |
| Check pass/fail counts per job | Span attributes on `diagnosis_job` in Cloud Trace |
| Pod-level memory working set (not RSS) | `bloo.pod.memory.working_set_bytes` via kubeletstats |
| SparkApplication lifecycle events | k8sobjects receiver → GCP Cloud Logging |

## 5. Gaps — old metrics with no OTEL replacement

| Old metric | Status | Recommendation |
|---|---|---|
| `blooquality_job_started_total` | **KEEP** — API-level submission counter, not replaceable by infra metrics | Keep `JobService` counter |
| `blooquality_job_completed_total` | **KEEP** — authoritative terminal state from SparkApplication CRD | Keep `SparkJobMetricsCollector` terminal-state logic only; remove resource polling |
| `blooquality_stage_duration_seconds` | Replaced by OTEL span durations in Cloud Trace | Remove PushGateway push; use OTEL traces |
| `blooquality_checks_executed_total` | Replaced by `bloo.checks_total` span attribute | Remove PushGateway push |
| `blooquality_check_failures_total` | Replaced by `bloo.checks_failed` span attribute | Remove PushGateway push |
| `blooquality_table_rows_total` | Replaced by `bloo.record_count` span attribute | Remove PushGateway push |

---

## 6. Recommended migration path

### Phase 1 — Activate bloo-monitoring (now)
```bash
make otel-install   # deploys Gateway + Agent to bq-monitoring namespace
```
Verify kubeletstats data appears in Cloud Monitoring:
```
custom.googleapis.com/bloo/pod/cpu/usage
custom.googleapis.com/bloo/pod/memory/working_set_bytes
```

### Phase 2 — Side-by-side validation (1–2 weeks after Phase 1)
Run one full diagnosis job. In Cloud Monitoring:
1. Confirm `bloo.pod.cpu.usage` appears with correct `bloo_tenant_id` label
2. Compare cost estimate from new formula vs old accumulated counter
3. Confirm `diagnosis_job` trace appears in Cloud Trace with all span attributes

### Phase 3 — Remove legacy resource polling
In `SparkJobMetricsCollector.java`:
- Remove `collectJobMetrics()` scheduler body for ACTIVE_STATES
- Keep terminal-state block (`blooquality_job_completed_total`) — no equivalent in OTEL
- Keep `JobService.blooquality_job_started_total` — no equivalent in OTEL

This removes `blooquality_job_cpu_millicore_seconds_total` and `blooquality_job_memory_mebibyte_seconds_total` from the live feed.

### Phase 4 — Remove PushGateway from diagnosis
Unset `PROMETHEUS_PUSHGATEWAY_URL` in diagnosis pod spec. Stage-level data is now in Cloud Trace spans.

---

## 7. Bug fixed in this session
- `prometheus-rules.yaml` had `namespace: monitoring` — corrected to `namespace: bq-monitoring`
- `bloo_tokens_remaining` / `bloo_tokens_allocated` in `BlooTokenBalanceCritical` alert reference non-existent metrics — alert will silently not fire until these are emitted
