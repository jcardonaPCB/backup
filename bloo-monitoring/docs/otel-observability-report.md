# OpenTelemetry en Bloo — Informe Técnico de Observabilidad

> **Proyecto:** Blooquality Platform — bloodev-proci
> **Fecha:** 2026-05-29
> **Estado:** Implementado — pendiente de despliegue en cluster

---

## Tabla de contenido

1. [Resumen ejecutivo](#1-resumen-ejecutivo)
2. [Estado anterior de la observabilidad](#2-estado-anterior)
3. [Arquitectura OTEL — diagrama completo](#3-arquitectura)
4. [Flujo de señales — diagrama de secuencia](#4-secuencia)
5. [Integraciones externas](#5-integraciones)
   - 5.1 IBM Instana
   - 5.2 Grafana
   - 5.3 Slack y sistemas de alertas
6. [Impacto en la observabilidad de Bloo](#6-impacto)
7. [Métricas clave del stack OTEL](#7-metricas)
8. [Tabla comparativa antes / después](#8-comparativa)
9. [Deuda técnica eliminada](#9-deuda)

---

## 1. Resumen ejecutivo

Blooquality procesaba jobs de Spark (diagnosis, profiling, remediation) sin ningún sistema de trazas distribuidas, con métricas de infraestructura con 30+ segundos de latencia de muestreo y hasta 60 minutos de latencia para datos de costo. Los logs de pods y los eventos de ciclo de vida de `SparkApplication` no estaban correlacionados con las métricas ni entre sí.

La implementación del **OpenTelemetry Collector** (Gateway + Agent DaemonSet) en el cluster GKE de `bloodev-proci` establece una capa de observabilidad unificada que:

- Captura **trazas distribuidas** de cada job (inicio → lectura → scan → escritura → fin) con atributos de negocio
- Reemplaza el polling aproximado de la Kubernetes Metrics API por datos de **CPU y RAM directos del kubelet** a 15 segundos
- **Correlaciona automáticamente** logs, métricas y trazas usando el mismo contexto de traza (W3C `traceparent`)
- Habilita **estimación de costo en tiempo real** por tenant, job type y rol (driver vs executor)
- Expone todos los signals a GCP Cloud Trace/Monitoring/Logging, IBM Instana, Grafana y sistemas de alertas vía Slack y PagerDuty desde un único punto de ingestión

---

## 2. Estado anterior

```
┌─────────────────────────────────────────────────────┐
│  STACK ANTERIOR — 3 canales desconectados           │
│                                                     │
│  API (Micrometer)  ──GMP──► Cloud Monitoring        │
│    blooquality_job_cpu_millicore_seconds_total       │
│    (Metrics API, 30s, sin driver/executor split)    │
│                                                     │
│  Diagnosis App  ──PushGateway──► Prometheus         │
│    blooquality_stage_duration_seconds               │
│    (solo si PROMETHEUS_PUSHGATEWAY_URL seteado)     │
│                                                     │
│  Pods  ──filelog sin estructura──► Cloud Logging    │
│    (sin correlación con métricas ni job lifecycle)  │
│                                                     │
│  SparkApplication CRD  ──sin monitoreo──► /dev/null │
│                                                     │
│  Latencia de costo: job end → CSV → CronJob         │
│                     1h → PostgreSQL = 60+ min       │
└─────────────────────────────────────────────────────┘
```

**Problemas estructurales identificados:**

| Problema | Impacto |
|---|---|
| Tres canales de métricas sin join key | Imposible cruzar costo con resultado de calidad |
| Métricas de CPU/RAM vía Metrics API (30s) | Subestima picos de consumo en jobs cortos |
| Sin trazas distribuidas | Diagnóstico de fallos requiere leer logs manualmente |
| Latencia de costo: 60+ min | Billing de tenants basado en datos históricos, no reales |
| Labels inconsistentes (`tenant` vs `bloo_tenant_id`) | Queries y alertas duplicadas por tenant |
| No hay visibilidad de executor vs driver | No se sabe si el costo viene del driver o del cluster de executors |

---

## 3. Arquitectura

```mermaid
graph TB
    subgraph Apps["Aplicaciones Bloo (bloo-spark / blooquality NS)"]
        DIAG["blooquality-diagnosis\nDriver Pod\nOTEL SDK → traces + metrics"]
        PROF["blooquality-profiling\nDriver Pod\nOTEL SDK → traces + metrics"]
        REM["blooquality-remediation\nDriver Pod\nOTEL SDK → traces + metrics"]
        API["blooquality-api-j\nQuarkus / Micrometer\nOTLP gRPC → Gateway"]
    end

    subgraph OtelLayer["OTEL Collector Layer (bq-monitoring NS)"]
        GW["OTEL Gateway\nDeployment — 1 replica\n─────────────────\nReceivers: OTLP gRPC+HTTP\nProcessors:\n  k8sattributes\n  resource/add_cluster\n  memory_limiter + batch\nExporters:\n  googlecloud\n  otlp/instana\n  debug"]

        AGT["OTEL Agent\nDaemonSet — 1 por nodo\n─────────────────\nReceivers:\n  kubeletstats :10250\n  filelog /var/log/pods\n  k8sobjects (SparkApp CRDs)\nProcessors:\n  k8sattributes\n  metricstransform/bloo_rename\nExporter: otlp/gateway"]
    end

    subgraph GCP["Google Cloud Platform — bloodev-proci"]
        CT["Cloud Trace\nTraces distribuidas\ndiagnosis_job, profiling_job\nremediation_job spans"]
        CM["Cloud Monitoring\ncustom.googleapis.com/bloo/*\nbloo_pod_cpu_usage\nbloo_pod_memory_working_set_bytes"]
        CL["Cloud Logging\nLogs estructurados\ncorrelacionados por trace_id"]
    end

    subgraph Instana["IBM Instana"]
        IB["Instana Backend\nOTLP endpoint\n─────────────────\nService Map\nDependency Graph\nSLA Tracking\nAI-based anomaly detection"]
    end

    subgraph Grafana["Grafana Cloud / Self-hosted"]
        GF["Grafana Dashboards\n─────────────────\nDS: Cloud Monitoring\nDS: Prometheus (GMP)\nDS: Tempo (traces)\nAlerting → Slack / PagerDuty"]
    end

    subgraph Alerts["Sistemas de Alertas"]
        SLACK["Slack\n#bloo-alerts\n#bloo-incidents"]
        PD["PagerDuty / Opsgenie\nOn-call rotation"]
        AM["Alertmanager\nPrometheusRule CRDs\nbloo-cost-estimation"]
    end

    DIAG & PROF & REM & API -- "OTLP gRPC :4317" --> GW
    AGT -- "OTLP gRPC\nkubeletstats + filelog\n+ k8sobjects" --> GW
    GW -- "traces" --> CT
    GW -- "metrics\ncustom.googleapis.com/bloo" --> CM
    GW -- "logs" --> CL
    GW -- "OTLP gRPC\ntrazas + métricas" --> IB
    CM -- "Cloud Monitoring DS" --> GF
    CT -- "via Tempo adapter" --> GF
    GF -- "webhook" --> SLACK
    GF -- "integration" --> PD
    AM -- "PrometheusRule alerts\nBlooJobRunningTooLong\nBlooTokenBalanceCritical" --> SLACK
    CM -- "Cloud Monitoring alerts\nchannel: Slack webhook" --> SLACK
    IB -- "Smart Alerts" --> SLACK & PD
```

### Componentes y responsabilidades

| Componente | Rol | Namespace |
|---|---|---|
| **OTEL Gateway** (Deployment) | Punto único de ingestión OTLP. Enriquece con k8sattributes, exporta a GCP + Instana | `bq-monitoring` |
| **OTEL Agent** (DaemonSet) | Lee kubeletstats, logs de pods, eventos SparkApplication; reenvía al Gateway | `bq-monitoring` |
| **bloo_telemetry.py** | SDK compartido para los 3 apps Spark. No-op si `OTEL_EXPORTER_OTLP_ENDPOINT` vacío | cada app |
| **k8sattributes processor** | Extrae `bloo.tenant_id`, `bloo.job_type`, `spark.role` de labels de pod automáticamente | Gateway + Agent |
| **metricstransform** | Renombra `k8s.pod.cpu.usage` → `bloo.pod.cpu.usage` para namespace limpio en GCP | Agent |
| **PrometheusRule** | Deriva `bloo:job:estimated_cost_usd_10m` y SLO alerts sobre datos de kubeletstats | `bq-monitoring` |

---

## 4. Secuencia

El siguiente diagrama muestra el flujo completo desde que la API submite un job hasta que los datos aparecen en Cloud Trace, Cloud Monitoring, Instana y Grafana.

```mermaid
sequenceDiagram
    actor Tenant as Tenant / App
    participant API as blooquality-api-j
    participant K8S as Kubernetes (SparkOperator)
    participant DRV as Diagnosis Driver Pod
    participant GW as OTEL Gateway
    participant AGT as OTEL Agent (DaemonSet)
    participant GCP as GCP Cloud Trace/Monitoring
    participant Instana as IBM Instana
    participant Grafana as Grafana

    Tenant->>API: POST /process/diagnosis {sourceId}
    API->>K8S: kubectl apply SparkApplication CRD
    Note over API: Emite blooquality_job_started_total{tenant, job_type}

    K8S->>DRV: Schedule Driver Pod (bloo-spark NS)
    Note over K8S: SparkApplication.status = SUBMITTED

    AGT->>K8S: k8sobjects watch → SparkApplication event (SUBMITTED)
    AGT->>GW: OTLP log: SparkApplication submitted {tenant, app_name}
    GW->>GCP: Cloud Logging: job lifecycle event

    DRV->>DRV: init_tracer("blooquality-diagnosis", tenant, "diagnosis")
    Note over DRV: TracerProvider registrado globalmente<br/>BatchSpanProcessor → OTLP gRPC → Gateway

    DRV->>GW: OTLP span START: diagnosis_job<br/>attrs: bloo.run_id, bloo.tenant_id
    Note over GW: k8sattributes enriquece con:<br/>bloo.tenant_id (del pod label)<br/>bloo.job_type, spark.role<br/>k8s.pod.name, k8s.node.name

    DRV->>DRV: config_provider.get_config() → span event "config_loaded"
    DRV->>DRV: execute_diagnosis() → span event "diagnosis_started"

    loop Cada 15 segundos mientras el job corre
        AGT->>K8S: kubeletstats scrape :10250/stats/summary
        Note over AGT: k8s.pod.cpu.usage (cores)<br/>k8s.pod.memory.working_set (bytes)
        AGT->>AGT: metricstransform → bloo.pod.cpu.usage
        AGT->>GW: OTLP metrics: bloo.pod.cpu.usage{bloo_tenant_id, spark_role}
        GW->>GCP: custom.googleapis.com/bloo/pod/cpu/usage
        GW->>Instana: OTLP metrics stream
    end

    DRV->>DRV: Soda scan complete → span event "diagnosis_complete"
    DRV->>GW: OTLP span attrs SET:<br/>bloo.checks_total, bloo.checks_passed<br/>bloo.checks_failed, bloo.duration_s, bloo.status

    AGT->>K8S: filelog: structured log lines from driver pod
    AGT->>GW: OTLP logs with trace_id correlation
    GW->>GCP: Cloud Logging (linked to trace)

    DRV->>DRV: shutdown_telemetry() — flush BatchSpanProcessor
    DRV->>GW: OTLP span END: diagnosis_job (duration = full job wall time)
    GW->>GCP: Cloud Trace: diagnosis_job span + child spans
    GW->>Instana: Trace: diagnosis_job + service map update

    K8S->>AGT: SparkApplication event: COMPLETED / FAILED
    AGT->>GW: OTLP log: terminal state event
    Note over API: SparkJobMetricsCollector: blooquality_job_completed_total++

    GCP->>Grafana: Cloud Monitoring DS: bloo_pod_cpu_usage, cost metrics
    Instana->>Grafana: (opcional) Instana DS plugin
    Note over Grafana: Dashboard: Costo por tenant en tiempo real<br/>Dashboard: Check pass/fail rates<br/>Dashboard: Job duration SLO
```

---

## 5. Integraciones externas

### 5.1 IBM Instana

IBM Instana soporta **OTLP nativo** como receptor de trazas y métricas desde la versión 1.238+. La integración se configura añadiendo un segundo exporter en `gateway-values.yaml`:

```yaml
exporters:
  googlecloud:
    project: bloodev-proci
    ...

  # IBM Instana — OTLP/gRPC endpoint
  otlp/instana:
    endpoint: "otlp-grpc.instana.io:443"
    headers:
      x-instana-key: "${env:INSTANA_AGENT_KEY}"
    tls:
      insecure: false

service:
  pipelines:
    traces:
      exporters: [googlecloud, otlp/instana, debug]
    metrics:
      exporters: [googlecloud, otlp/instana, debug]
    logs:
      exporters: [googlecloud, otlp/instana, debug]
```

**Variable de entorno a añadir en el Deployment del Gateway:**
```yaml
env:
  - name: INSTANA_AGENT_KEY
    valueFrom:
      secretKeyRef:
        name: instana-credentials
        key: agent-key
```

**Capacidades de Instana que se activan con OTEL:**

| Capacidad | Descripción | Señal OTEL requerida |
|---|---|---|
| **Service Map automático** | Visualiza las dependencias: API → Gateway → GCP, por tenant | Traces |
| **SLA/SLO tracking** | Detecta degradación de latencia por tenant o job_type | Traces + Metrics |
| **Anomaly Detection (AI)** | Alerta cuando `bloo.checks_failed` aumenta anómalamente vs baseline | Metrics |
| **Unbounded Analytics** | Búsqueda de trazas por `bloo.tenant_id`, `bloo.run_id` o `bloo.status=failed` | Traces |
| **Infrastructure Correlation** | Cruza métricas de nodo GKE con latencia del job que corría en ese nodo | Traces + Metrics |
| **Log Analytics** | Agrupa logs de pods por trace_id para ver todo el contexto de un job fallido | Logs |

**Configuración del pipeline Bloo → Instana:**
```
diagnosis_job span
  └── attrs: bloo.tenant_id, bloo.checks_failed, bloo.status
           ↓
  Instana Application Perspective: "Blooquality Diagnosis"
           ↓
  Smart Alert: checks_failed > 0 AND status = failed → PagerDuty
```

---

### 5.2 Grafana

Grafana se conecta a los datos de bloo-monitoring a través de tres data sources:

#### Data Source 1 — Google Cloud Monitoring
Muestra las métricas de kubeletstats renombradas y las recording rules de costo.

```
Dashboard: Bloo Cost Estimation
─────────────────────────────────────────────────────────
Panel: CPU Cost Rate por Tenant (tiempo real)
  Query: custom.googleapis.com/bloo/pod/cpu/usage
         grouped by: bloo_tenant_id, bloo_job_type
         formula: value * 0.000011  [USD/s]

Panel: RAM Cost Rate por Tenant
  Query: custom.googleapis.com/bloo/pod/memory/working_set_bytes
         formula: value / 1073741824 * 0.0000025  [USD/s]

Panel: Costo acumulado por job (rolling 10m)
  Query: bloo:job:estimated_cost_usd_10m
         grouped by: bloo_tenant_id, bloo_job_type

Panel: Driver vs Executor cost split
  Query: bloo_pod_cpu_usage filtered by spark_role=driver|executor
```

#### Data Source 2 — Google Managed Prometheus (GMP)
Para los contadores del API que siguen siendo relevantes:

```
Dashboard: Bloo Job Operations
─────────────────────────────────────────────────────────
Panel: Jobs started per tenant/type (rate)
  Query: rate(blooquality_job_started_total[5m])

Panel: Jobs completed — success vs failure
  Query: sum by (tenant, job_type, status)
         (blooquality_job_completed_total)

Panel: Active jobs (running - completed)
  Query: blooquality_job_started_total
         - blooquality_job_completed_total
```

#### Data Source 3 — Grafana Tempo (opcional, si se añade Tempo al stack)
Para trazas en Grafana sin depender de Cloud Trace:

```yaml
# Añadir en gateway-values.yaml
exporters:
  otlp/tempo:
    endpoint: "tempo.bq-monitoring.svc:4317"
    tls:
      insecure: true

service:
  pipelines:
    traces:
      exporters: [googlecloud, otlp/instana, otlp/tempo, debug]
```

**Integración TraceQL en Grafana:**
```
{resource.bloo.tenant_id="sandford"} && {span.bloo.status="failed"}
→ muestra todos los jobs fallidos de sandford con duración y atributos
```

---

### 5.3 Slack y sistemas de alertas

Hay tres caminos independientes para alertas hacia Slack, con niveles de urgencia distintos:

#### Camino 1 — Google Cloud Monitoring Alerts → Slack (bajo latencia, sin intermediarios)

```
Cloud Monitoring Alert Policy
  Condition: bloo/pod/cpu/usage > X para tenant Y durante 5m
  Notification Channel: Slack webhook
  Channel: #bloo-alerts
```

Configuración via `gcloud`:
```bash
gcloud alpha monitoring channels create \
  --channel-labels=url=https://hooks.slack.com/services/T.../B.../... \
  --type=slack \
  --display-name="bloo-alerts-slack"
```

#### Camino 2 — Prometheus Alertmanager → Slack (reglas de negocio sobre recording rules)

Las `PrometheusRule` en `bq-monitoring` producen alertas que Alertmanager enruta:

```yaml
# alertmanager-config.yaml
route:
  receiver: slack-bloo
  routes:
    - match:
        severity: critical
      receiver: pagerduty-oncall
    - match:
        severity: warning
      receiver: slack-bloo

receivers:
  - name: slack-bloo
    slack_configs:
      - api_url: "${SLACK_WEBHOOK_URL}"
        channel: "#bloo-alerts"
        title: "{{ .GroupLabels.alertname }}"
        text: |
          *Tenant:* {{ .CommonLabels.bloo_tenant_id }}
          *Job type:* {{ .CommonLabels.bloo_job_type }}
          *Summary:* {{ .CommonAnnotations.summary }}

  - name: pagerduty-oncall
    pagerduty_configs:
      - routing_key: "${PAGERDUTY_KEY}"
        description: "{{ .CommonAnnotations.description }}"
```

**Alertas activas del stack OTEL:**

| Alerta | Condición | Severidad | Canal |
|---|---|---|---|
| `BlooJobRunningTooLong` | Job activo >2h en `bloo-spark` | Warning | #bloo-alerts |
| `BlooTokenBalanceCritical` | `bloo_tokens_remaining / bloo_tokens_allocated < 0.10` | Critical | PagerDuty + #bloo-incidents |
| `BlooCPUCostSpike` (custom) | `bloo:pod:cpu_cost_usd_rate` > umbral × 2 por 10m | Warning | #bloo-alerts |
| `BlooJobFailureRate` (custom) | `rate(blooquality_job_completed_total{status="failed"}[1h]) > 0.3` | Critical | PagerDuty |

#### Camino 3 — IBM Instana Smart Alerts → Slack + PagerDuty

Instana detecta anomalías sobre las trazas y métricas OTEL automáticamente:

```
Instana Alert Channel:
  Integration type: Slack
  Webhook: https://hooks.slack.com/...
  Channel: #bloo-incidents

Instana Alert Rules (AI-based):
  - Latencia de diagnosis_job > baseline * 2 (anomaly detection)
  - bloo.checks_failed > 0 Y bloo.status = "failed" (threshold)
  - Error rate en traces > 5% para cualquier service (threshold)
```

**Matriz de alertas consolidada:**

```
Severidad | Evento                          | Canal     | Tiempo de respuesta objetivo
──────────┼─────────────────────────────────┼───────────┼──────────────────────────────
CRITICAL  │ Token balance <10%              │ PagerDuty │ 15 min
CRITICAL  │ Job failure rate >30%/h         │ PagerDuty │ 15 min
CRITICAL  │ OTEL Gateway down               │ PagerDuty │ 5 min
WARNING   │ Job running >2h                 │ Slack     │ 2h
WARNING   │ CPU cost spike >2x baseline     │ Slack     │ 4h
INFO      │ Job completed (success)         │ Slack     │ N/A (informativo)
```

---

## 6. Impacto en la observabilidad de Bloo

### 6.1 Cobertura por dimensión

| Dimensión de observabilidad | Antes | Con OTEL |
|---|---|---|
| **Trazas distribuidas** | ❌ No existían | ✅ Cada job: diagnosis, profiling, remediation |
| **Latencia por etapa** | Solo en logs texto | ✅ Span durations en Cloud Trace + Instana |
| **Métricas de infraestructura** | Metrics API 30s, solo pod-level | ✅ Kubelet 15s, container-level, driver vs executor |
| **Correlación log ↔ traza** | ❌ Imposible | ✅ trace_id en cada log line → Cloud Logging |
| **Costo por tenant en tiempo real** | 60+ min de latencia | ✅ 15s de latencia vía kubeletstats |
| **Eventos de ciclo de vida de job** | ❌ Sin monitoreo | ✅ SparkApplication CRD watch vía k8sobjects |
| **Atribución automática de tenant** | Manual en cada métrica | ✅ k8sattributes automático desde pod labels |
| **Driver vs Executor cost split** | ❌ Imposible | ✅ `spark.role` label en todas las métricas |
| **Alertas de SLO de jobs** | ❌ No existían | ✅ BlooJobRunningTooLong >2h |
| **Anomaly detection (AI)** | ❌ No disponible | ✅ IBM Instana sobre trazas OTEL |

### 6.2 Mejora en tiempo medio de diagnóstico (MTTR)

**Escenario: un job de diagnosis falla silenciosamente.**

| Paso | Antes | Con OTEL |
|---|---|---|
| Detección | El tenant reporta resultado vacío (minutos a horas) | Alerta automática: `bloo.status=failed` span en <1 min |
| Localización | Buscar en Cloud Logging por nombre de pod (manual) | Click en trace → span con `span.record_exception()` |
| Contexto | Leer 200 líneas de logs no estructurados | Ver atributos: `bloo.checks_total=0`, `bloo.source_count=3` |
| Causa raíz | No correlacionado con métricas de infra | CPU spike en el nodo visible en el mismo trace timeline |
| Estimado: | **30–90 minutos** | **5–10 minutos** |

### 6.3 Cobertura por app de Bloo

| App | Trazas | Métricas infra | Logs estructurados | Costo por job |
|---|---|---|---|---|
| `blooquality-diagnosis` | ✅ `diagnosis_job` | ✅ kubeletstats | ✅ filelog | ✅ |
| `blooquality-profiling` | ✅ `profiling_job` | ✅ kubeletstats | ✅ filelog | ✅ |
| `blooquality-remediation` | ✅ `remediation_job` | ✅ kubeletstats | ✅ filelog | ✅ |
| `blooquality-api-j` | ✅ vía OTLP Quarkus | ✅ Micrometer | ✅ filelog | N/A |
| `blooquality-catalog` | ⚠️ pendiente SDK | ✅ kubeletstats | ✅ filelog | ✅ (si hay pods) |
| Nodos GKE | N/A | ✅ `k8s.node.cpu.usage` | N/A | N/A |

### 6.4 Señales emitidas por job de Spark

Cada ejecución de un job de diagnosis/profiling/remediation produce:

```
1 traza
  └── 1 span raíz (diagnosis_job / profiling_job / remediation_job)
      ├── 3–5 span events (config_loaded, spark_initialized, data_loaded, ...)
      ├── 8–12 span attributes de negocio
      └── error recording si falla (exception + stack trace)

N métricas de kubeletstats  (N = número de pods activos × duración / 15s)
  └── bloo.pod.cpu.usage{driver} + bloo.pod.cpu.usage{executor×M}
  └── bloo.pod.memory.working_set_bytes (mismo desglose)

K log lines del driver + executors
  └── correlacionados por trace_id con el span raíz
```

---

## 7. Métricas clave del stack OTEL

### Métricas de infraestructura (kubeletstats)

| Nombre en GCP | Fórmula de costo | Resolución | Labels clave |
|---|---|---|---|
| `custom.googleapis.com/bloo/pod/cpu/usage` | `× 0.000011 USD/core/s` | 15 s | `bloo_tenant_id`, `bloo_job_type`, `spark_role` |
| `custom.googleapis.com/bloo/pod/memory/working_set_bytes` | `÷ 1073741824 × 0.0000025 USD/GiB/s` | 15 s | mismo |
| `k8s/node/cpu/usage` | referencia de capacidad | 15 s | `k8s_node_name` |

### Recording rules derivadas (Prometheus)

| Métrica derivada | Descripción | Uso |
|---|---|---|
| `bloo:pod:cpu_cost_usd_rate` | USD/s por pod | Dashboard tiempo real |
| `bloo:pod:ram_cost_usd_rate` | USD/s por pod | Dashboard tiempo real |
| `bloo:job:estimated_cost_usd_10m` | Costo total job rolling 10m | Billing preview |
| `bloo:job:executor_cost_usd_10m` | Solo executors | Optimización cluster |

### Atributos de trace (Cloud Trace / Instana)

| Atributo | Apps | Tipo |
|---|---|---|
| `bloo.tenant_id` | todas | string |
| `bloo.run_id` | diagnosis, remediation | string (UUID) |
| `bloo.checks_total` / `bloo.checks_passed` / `bloo.checks_failed` | diagnosis | int |
| `bloo.source_count` / `bloo.rule_count` | diagnosis, remediation | int |
| `bloo.record_count` / `bloo.column_count` | profiling | int |
| `bloo.records_total` / `bloo.records_transformed` | remediation | int |
| `bloo.duration_s` | todas | float |
| `bloo.status` | todas | `success` \| `failed` \| `no_checks` |
| `bloo.source_table` | profiling | string |

---

## 8. Comparativa antes / después

| Capacidad | Stack anterior | Stack OTEL |
|---|---|---|
| **Tiempo hasta primer dato de costo** | 60+ min (CronJob horario) | 15 s (kubeletstats) |
| **Granularidad de muestreo CPU/RAM** | 30 s (Metrics API) | 15 s (kubelet directo) |
| **Separación driver vs executor** | ❌ | ✅ label `spark.role` |
| **Trazas de job** | ❌ | ✅ Cloud Trace + Instana |
| **Correlación log ↔ traza** | ❌ | ✅ W3C trace_id en logs |
| **Eventos CRD SparkApplication** | ❌ | ✅ k8sobjects watch |
| **Atribución automática de tenant** | Manual (app a app) | ✅ k8sattributes processor |
| **Anomaly detection** | ❌ | ✅ IBM Instana AI |
| **Alertas de SLO de job** | ❌ | ✅ BlooJobRunningTooLong |
| **Dashboard de costo en tiempo real** | ❌ | ✅ Grafana + Cloud Monitoring |
| **Multi-backend (GCP + Instana + Grafana)** | ❌ | ✅ Single Gateway, múltiples exporters |
| **Iteración local (sin cluster)** | Requiere K8s real | ✅ SDK es no-op si endpoint vacío |
| **Número de canales de métricas** | 3 (GMP, PushGateway, logs texto) | 1 (OTEL Gateway) |

---

## 9. Deuda técnica eliminada

| Item | Descripción | Estado |
|---|---|---|
| `SparkJobMetricsCollector` (resource polling) | Sustituido por kubeletstats (más preciso, sin RBAC adicional al collector) | Pendiente remoción en Phase 3 |
| `_PrometheusMetrics` PushGateway en diagnosis | Sustituido por span attributes en Cloud Trace | Pendiente remoción en Phase 4 |
| CronJob de ledger de costos (stack anterior) | Eliminado — stack viejo borrado completo | ✅ Hecho |
| CSV PVC ReadWriteOnce handoff | Eliminado | ✅ Hecho |
| `cost_scraper` kubectl polling | Eliminado | ✅ Hecho |
| Labels inconsistentes (`tenant` vs `bloo_tenant_id`) | Consolidado en `bloo_tenant_id` vía k8sattributes | ✅ En el stack OTEL |
| Dos schemas Prometheus incompatibles | millicore-seconds (API) vs whole-core gauges (kubeletstats) — nuevo schema único | En transición |

---

> Ver también: [`docs/metric-comparison.md`](metric-comparison.md) — inventario completo de métricas existentes vs nuevas con análisis de conflictos.
