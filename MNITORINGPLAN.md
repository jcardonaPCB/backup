Ready for review
Select text to add comments on the plan
Monitoring Layer Evaluation — bloo-monitoring vs. Full Bloo Stack
Context
The user shared GCP Cloud Monitoring screenshots showing blooquality_job_memory_mebibyte_seconds_total and blooquality_job_cpu_millicore_seconds_total being queried via PromQL. These metrics come from the diagnosis app's own PushGateway pushes — not from bloo-monitoring. The bloo-monitoring cost_scraper pushes different metrics in different units (blooquality_job_cpu_seconds_total in whole cores, blooquality_job_mem_gb_seconds_total in GB). Two systems are measuring the same thing in incompatible units, with no correlation between them. The request is to determine whether the current monitoring architecture is suitable for near-real-time tracking of profiling, diagnosis, and remediation jobs, and to propose a better architecture if the iteration cycle exceeds 2 hours.

Section 1 — End-to-End Latency Trace (Current Architecture)
Tracing one full monitoring validation cycle from job submission to confirmed ledger entry:

T+0:00     Frontend → Blooquality API: POST /jobs/run-diag
T+0:01     API → Kubernetes: CREATE SparkApplication CRD (bloo-spark NS)
T+0:02     Yunikorn schedules driver pod; image pull begins
T+0:03–05  Driver pod reaches Running state
T+0:05     cost_scraper poll loop (5s) detects driver pod
T+0:05     cost_scraper begins kubectl top polling (every 10s)
T+0:05     Diagnosis app: driver begins JDBC reads, Soda/AI checks
T+N        Diagnosis app: pushes metrics to PushGateway (at job end)
T+N+30s    Prometheus scrapes PushGateway — metrics visible in GCP Monitoring
T+N+10s    cost_scraper detects terminal pod phase (10s poll lag)
T+N+10s    cost_scraper queries Prometheus for blooquality_table_rows_total
T+N+10s    cost_scraper writes CSV row (ledger_written=False)
T+N+0–60m  token_engine CronJob fires (worst case: 59 min 59 sec wait)
T+N+60m    token_transaction INSERT committed to PostgreSQL
T+N+60m    tenant_monthly_balance materialized view refreshed
T+N+60m    token_api can return updated balance

TOTAL LEDGER LATENCY AFTER JOB COMPLETION: up to 61+ minutes
TOTAL VALIDATION CYCLE (code change → confirmed working): 2–3 hours
Verdict: The >2 hour threshold is exceeded. The CronJob alone contributes up to 60 minutes. Adding image build, push, deploy, job submission, and job execution time, a single monitoring validation iteration routinely takes 2–3 hours.

Section 2 — Architectural Bottlenecks Identified
B1 — Metric Unit Mismatch Between Two Systems (Critical)
diagnosis app pushes: blooquality_job_cpu_millicore_seconds_total (counter, millicores), blooquality_job_memory_mebibyte_seconds_total (counter, MiB-seconds)
cost_scraper pushes: blooquality_job_cpu_seconds_total (gauge, CPU-cores), blooquality_job_mem_gb_seconds_total (gauge, GB)
No shared label schema (diagnosis uses tenant+job_type; cost_scraper uses app_selector+namespace)
The GCP Monitoring dashboard shows the diagnosis app's metrics, not the cost_scraper's — cost_scraper metrics are invisible in GCP Monitoring
Risk: Double-accounting, no join key between the two metric series
B2 — Single-Job Sequential Processing (Critical)
while True:
    job_info = wait_for_job_start()   # picks ONE driver arbitrarily
    while job_still_running(selector):
        # monitors THAT job exclusively
    save_results(...)
# all concurrent jobs on other tenants are completely missed
Multi-tenant deployments with concurrent profiling/diagnosis/remediation jobs on different tenants will have most jobs go unmonitored.

B3 — kubectl Polling vs. Kubernetes Watch API (High)
kubectl get pods every 5s (idle wait) + kubectl top pods every 10s (during job) = subprocess spawn overhead every scrape
kubectl binary pinned to "latest stable at build time" — version drift risk
RBAC ClusterRole grants pod read across ALL namespaces; Kubernetes Watch API would scope to one namespace and use server-sent events instead of polling
10-second polling interval means up to 10 CPU/RAM seconds are missed per cycle
B4 — CSV PVC Intermediate Store (Medium)
ReadWriteOnce PVC: cost_scraper and token_engine must run on the same node — breaks with multi-node clusters or node rescheduling
No atomic write: a cost_scraper crash mid-write corrupts the CSV
token_engine reads the entire CSV on each hourly run: O(N) read for O(1) new rows
Concurrent write guard: if cost_scraper writes while token_engine reads, pandas may read a partial row
B5 — CronJob Ledger Delay (High)
Up to 60 minutes between job completion and cost appearing in token_transactions
concurrencyPolicy: Forbid means a slow run delays the next run further
No retry on partial failure: a crashed token_engine leaves CSV rows unprocessed until the next hourly trigger
B6 — Prometheus PushGateway Semantic Mismatch (High)
PushGateway is designed for batch jobs that report once and exit — correct use
But cost_scraper pushes Gauges (not Counters) with app_selector as a label → unbounded cardinality as jobs accumulate
"Last write wins": if two jobs happen to share the same app_selector, the second overwrites the first
PushGateway does not auto-delete stale metrics — old job data lingers until explicit DELETE
The increase(counter[1h]) PromQL shown in the screenshot only works on Counters; cost_scraper pushes Gauges that cannot be used this way
B7 — Prometheus as Row-Count Source (Medium)
The cost_scraper queries Prometheus for blooquality_table_rows_total to get processed row counts, creating a coupling:

diagnosis app → PushGateway → Prometheus scrape (30-60s) → cost_scraper query
If Prometheus scrape hasn't happened yet when the cost_scraper reads it (race condition), row_count = 0 → cost_per_record = 0 stored in the ledger permanently. No retry mechanism.

B8 — Observability Gap: No Job State Tracking in the API (Medium)
Blooquality API polls Kubernetes SparkApplication CRDs for job status: GET /jobs → list SparkApplications by tenant label
There is no internal job state store — if the SparkApplication CRD is deleted or garbage-collected, job history is gone
No webhook or callback when a job completes: clients must poll /jobs endpoint
token_transactions table only records cost; no job_started_at, job_completed_at, spark_app_id linkage to the API's tenant DB
B9 — Local Development Friction (Medium)
To test cost_scraper changes locally:

Run k3d cluster with Prometheus + PushGateway
Build and import Docker image (build + k3d image import)
Submit a real Spark job (requires diagnosis/profiling image, etcd, Cloud SQL)
Wait for job lifecycle
Manually trigger token_engine (make run-engine)
Verify PostgreSQL
No mock/stub mode exists. No unit test for the main scraping loop. Estimated local iteration: 45–90 minutes per change.

B10 — CI/CD Execution Impact (Low-Medium)
Three Docker images must be rebuilt for any monitoring change
No automated integration test: there's no way to verify end-to-end behavior in CI without a live cluster
Helm chart for the API does not include bloo-monitoring manifests — deployment is manual (make apply)
Section 3 — GCP Monitoring Integration Assessment
What's Actually Being Monitored in the Screenshots
The GCP Monitoring Metrics Explorer shows:

Category: Blooquality → 4 metrics: blooquality_job_completed_total, blooquality_job_cpu_millicore_seconds_total, blooquality_job_memory_mebibyte_seconds_total, blooquality_job_started_total
These are Counter metrics pushed by the diagnosis Spark app itself (via prometheus_client → PushGateway → Prometheus → GCP Managed Prometheus federation)
The bloo-monitoring metrics (blooquality_cost_usd_total, etc.) do NOT appear in GCP Monitoring — they exist only in the self-hosted Prometheus instance
Prometheus Scraping of GCP Metrics — Is It the Right Approach?
For infrastructure metrics (node CPU/RAM): GKE already exposes these natively via GCP Monitoring without any Prometheus setup. kubernetes.io/container/cpu/core_usage_time and kubernetes.io/container/memory/used_bytes are available out of the box, filterable by pod_name, namespace, label_app, with no custom scraping required.

For business workflow tracking (cost, tokens, job lifecycle): Prometheus/GCP Monitoring is the wrong layer entirely. These are discrete events, not time-series measurements. The current approach forces events into gauges, losing the event semantics.

Conclusion: The Prometheus integration is appropriate only for the diagnosis app's job-duration and row-count counters (which are already working). The cost_scraper's kubectl-based approach is redundant with native GKE metrics and adds operational complexity for zero benefit over the GKE-native path.

Section 4 — Architectural Comparison
Current Architecture
graph TD
    SparkJob["Spark Job Pod"] -- "push_to_gateway()" --> PGW["PushGateway :9091"]
    CostScraper["cost-scraper\n(kubectl poll every 10s)"] -- "kubectl top" --> KubeAPI
    CostScraper -- "query blooquality_table_rows_total" --> Prom["Prometheus :9090"]
    PGW -- "scrape (30-60s)" --> Prom
    Prom -- "GMP federation" --> GCPMon["GCP Monitoring"]
    CostScraper -- "append row" --> CSV["cost_history.csv\n(PVC)"]
    TokenEngine["token-engine\n(CronJob hourly)"] -- "read CSV" --> CSV
    TokenEngine -- "INSERT token_transactions" --> PG["PostgreSQL\nspark_tokens"]
    TokenAPI["token-api"] -- "SELECT views" --> PG

    style CostScraper fill:#ff9999
    style CSV fill:#ff9999
    style TokenEngine fill:#ffcc99
Latency profile: job end → 60+ min → ledger
Local dev cost: 45-90 min per iteration
Concurrent job support: 1 job at a time
Metric consistency: 2 incompatible metric schemas

Proposed Architecture
graph TD
    SparkJob["Spark Job Pod\n(diagnosis/profiling/remediation)"] -- "OTEL span + structured log\n(job_started, job_completed)" --> OtelCol["OTEL Collector\n(sidecar or DaemonSet)"]
    OtelJob["Spark Job Pod\n(at completion)"] -- "POST /internal/jobs/complete\n{tenant_id, selector, cost_data}" --> API["Blooquality API\n(new /internal/jobs endpoint)"]
    API -- "INSERT token_transactions\n(direct, real-time)" --> PG["PostgreSQL\nspark_tokens"]
    OtelCol -- "traces + metrics" --> GCPTrace["GCP Cloud Trace"]
    OtelCol -- "structured logs" --> GCPLog["GCP Cloud Logging"]
    OtelCol -- "OTEL metrics" --> GCPMon["GCP Monitoring\n(one unified schema)"]
    GKENative["GKE Native Metrics\n(no custom scraper needed)"] -- "pod CPU/RAM\nkubernetes.io/container/*" --> GCPMon
    PG -- "SELECT views" --> TokenAPI["token-api\n(unchanged)"]
    SparkOp["Spark Operator\nwebhook"] -- "SparkApplication\nstatus change events" --> API

    style API fill:#99ff99
    style GKENative fill:#99ff99
    style OtelCol fill:#99ccff
Latency profile: job end → <5 sec → ledger
Local dev cost: unit-testable, no cluster required
Concurrent job support: unlimited
Metric consistency: one unified schema via OTEL

Section 5 — Recommended Target Architecture
Layer 1: Infrastructure Metrics (Replace cost_scraper's kubectl polling)
Use GKE native Kubernetes metrics via GCP Managed Prometheus.

GKE already exports:

kubernetes.io/container/cpu/core_usage_time — cumulative CPU-seconds per pod
kubernetes.io/container/memory/used_bytes — RAM per pod
No custom scraper needed. Cost calculation from these metrics:

cpu_cost = delta(cpu/core_usage_time, job_duration) × PRICE_CPU_PER_SEC
ram_cost = avg(memory/used_bytes, job_duration) / 1e9 × job_duration × PRICE_RAM_PER_GB_SEC
Filterable by pod_name label prefix matching spark-app-selector value.

Layer 2: Job Lifecycle Events (Replace CSV + CronJob)
Add a /internal/jobs/complete webhook endpoint to Blooquality API that:

Receives {tenant_id, job_selector, job_type, job_name, duration_sec, cpu_seconds, mem_gb_seconds, total_cost_usd, rows_processed} as JSON
Inserts directly into token_transactions with ON CONFLICT DO NOTHING (idempotency already in schema)
Calls refresh_balances()
Returns 200 OK
This endpoint is called by the Spark job's Python driver at completion (last step in main.py finally block). Removes the need for:

PVC
cost_history.csv
token_engine CronJob
cost_scraper Deployment
kubectl binary in any container
ReadWriteOnce PVC constraint
Alternatively (or additionally): Use the Spark Operator's admission webhook or a Kubernetes controller that watches SparkApplication CRD status transitions (RUNNING → COMPLETED/FAILED) and triggers the same insert.

Layer 3: OpenTelemetry for Distributed Tracing
Add OTEL SDK to all three Spark apps (diagnosis, profiling, remediation).

Each job emits one trace:

Trace: diagnosis_job  (tenant=demo, source=my_table)
├── Span: jdbc_read_source_table       duration=Xs
├── Span: soda_scan_execute            duration=Ys
├── Span: ai_vertex_check              duration=Zs
├── Span: write_results_to_postgres    duration=Ws
└── Span: emit_cost_webhook            duration=<1s
Attributes on root span: tenant_id, job_type, job_selector, rows_processed, total_cost_usd.

OTEL Collector DaemonSet on GKE → GCP Cloud Trace (traces) + GCP Cloud Logging (events) + GCP Monitoring (metrics via OTEL Protocol).

Layer 4: Unified Metric Schema
Replace the two incompatible Prometheus metric schemas with a single OTEL Metrics schema:

Metric Name	Type	Labels	Description
bloo.job.duration_seconds	Histogram	tenant, job_type, status	Job wall-clock duration
bloo.job.cpu_seconds	Counter	tenant, job_type	Cumulative CPU-seconds
bloo.job.mem_gb_seconds	Counter	tenant, job_type	Cumulative GB-seconds RAM
bloo.job.rows_processed	Counter	tenant, job_type, source	Rows processed per job
bloo.job.cost_usd	Counter	tenant, job_type	Cumulative USD cost
bloo.tokens.balance	Gauge	tenant	Current token balance (refreshed on debit)
All metrics carry the same label schema → joinable in GCP Monitoring dashboards.

Section 6 — Migration Strategy
Phase 0: Quick Wins (1 week, no breaking changes)
Fix token_engine CronJob delay: Change schedule from 0 * * * * (hourly) to */5 * * * * (every 5 min). Reduces worst-case latency from 60 min to 5 min with zero code changes.
Fix cost_scraper concurrent job blindspot: Add thread-per-job model (Python threading.Thread) so scraper monitors all running Spark jobs simultaneously instead of sequentially.
Fix metric unit inconsistency: Align cost_scraper metrics to match diagnosis app units (millicore_seconds and mebibyte_seconds) so both metric series are joinable in GCP Monitoring by label.
Phase 1: Eliminate CSV Handoff (2-3 weeks)
Add TOKEN_DB_* connection support directly to cost_scraper
On job completion: write directly to token_transactions instead of CSV
Keep CSV write as backup/audit trail (append-only, no longer the primary path)
Remove token_engine CronJob (replace with a lightweight once mode for CSV backfill only)
Update cost-history-pvc PVC to optional/dev-only
Files to modify:

cost_scraper/cost_scraper.py: add write_debit_job() call at save_results() completion (reuse token_platform.token_engine.write_debit_job)
token_platform/token_engine.py: add --once flag for ad-hoc CSV backfill
manifests/token-engine/cronjob.yaml: delete or change to */5 * * * * backup mode
manifests/cost-scraper/deployment.yaml: add TOKEN_DB_* env vars from secret
Phase 2: Replace kubectl Polling with Kubernetes Watch (2-3 weeks)
Replace subprocess.run("kubectl top pod") with kubernetes Python client (pip install kubernetes)
Use watch.Watch().stream(v1.list_namespaced_pod) for event-driven pod detection
Use custom metrics API (apis/metrics.k8s.io) for CPU/RAM instead of kubectl top
Remove kubectl binary installation from cost_scraper Dockerfile → image size reduction
Files to modify:

cost_scraper/cost_scraper.py: replace get_spark_pods(), get_kubectl_top() with kubernetes client calls
cost_scraper/Dockerfile: remove kubectl download step
manifests/rbac.yaml: add metrics.k8s.io API group to ClusterRole
Phase 3: Add Job Completion Webhook to Blooquality API (3-4 weeks)
Add POST /internal/jobs/complete endpoint in Blooquality API (Java/Quarkus)
Validate request against a pre-shared HMAC secret
Insert into token_transactions directly via existing JPA/Hibernate multi-tenant resolver
Call Spark job's finally block to emit completion event
This makes cost_scraper optional (infrastructure metrics only) or removable entirely
Files to create/modify:

blooquality-api-j: new InternalJobController.java, JobCompletionService.java
blooquality-diagnosis/main.py, blooquality-profiling/main.py, blooquality-remediation/main.py: add finally block with HTTP POST to API
Phase 4: OpenTelemetry Integration (4-6 weeks)
Add opentelemetry-sdk + opentelemetry-exporter-otlp to all Spark apps (pyproject.toml)
Wrap key operations in spans (JDBC read, Soda scan, AI calls, results write)
Deploy OTEL Collector as DaemonSet in GKE → export to GCP Cloud Trace + GCP Monitoring
Remove self-hosted Prometheus + PushGateway (replace with GCP Managed Prometheus for remaining Kubernetes infra metrics)
Section 7 — Push vs. Pull Metrics Discussion
Approach	Latency	Reliability	Batch Job Fit	Complexity
Pull (Prometheus scrape)	15-60s	High (server-initiated)	Poor (pod must stay alive)	Medium
Push to PushGateway	15-90s (scrape lag)	Medium (last-write-wins)	Good (fire-and-forget)	Low
Direct DB write (webhook)	<1s	High (transactional)	Excellent	Low
OTEL push (OTLP/gRPC)	1-5s	High (ack'd delivery)	Excellent	Medium
GKE native metrics	60s	Very high (managed)	Good (infrastructure only)	None
Recommendation: Use direct DB writes for business events (job cost, token debits) and GKE native metrics + OTEL for infrastructure and distributed tracing. PushGateway is acceptable as a fallback but should not be the primary path for cost accounting.

Section 8 — Logs/Traces/Events vs. Prometheus Metrics for Job State
Job state transitions (PENDING → RUNNING → COMPLETED) are discrete events, not continuous measurements. Prometheus metrics are designed for continuous measurements (rates, gauges, histograms). Using Prometheus Gauges to track discrete events causes:

Loss of event ordering (Prometheus is not an event store)
Inability to answer "how many jobs completed in the last 5 minutes" on new deployments (Counters would support this; the current Gauges don't)
Stale metrics when jobs are re-submitted with the same app_selector
Recommendation by signal type:

Signal	Current	Recommended
Job started/completed events	Prometheus Gauge	GCP Cloud Logging (structured) + DB insert
Job CPU/RAM usage (infrastructure)	kubectl poll → PushGateway	GKE native metrics (no code needed)
Job cost/tokens	CSV → PostgreSQL (hourly)	Direct DB write (<1s)
Job execution traces (spans)	Not implemented	GCP Cloud Trace via OTEL
Error rates and SLOs	Not implemented	OTEL Metrics → GCP Monitoring
Token balance visibility	token_api HTTP	token_api HTTP (keep, simplify latency)
Section 9 — Local Development Friction Analysis
Current State (Heavy)
Requires: k3d, kubectl, Prometheus, PushGateway, PostgreSQL, Spark namespace with real jobs
No unit tests for scraping loop
No mock mode
Estimated iteration time: 45–90 min
With Proposed Changes
cost_scraper.py: testable with kubernetes Python client mocked via unittest.mock
token_engine.py: testable with SQLite or local PostgreSQL (no PVC needed)
token_api: testable with pytest + psycopg2 against local PostgreSQL
Webhook endpoint in API: testable with @QuarkusTest unit test
End-to-end local test: submit a fake SparkApplication manifest to k3d, verify webhook fires, verify token_transactions row
Estimated local iteration time after migration: 5–15 min (build + test, no Spark cluster needed for monitoring layer changes)

Section 10 — Cost Implications
Component	Current Cost Driver	Optimized
cost_scraper Deployment	Always-running pod (24/7)	Can be replaced by event-driven webhook (zero idle cost)
token_engine CronJob	Hourly pod spin-up	Eliminated (replaced by synchronous DB write)
PVC 500Mi	Always allocated	Eliminated
kubectl subprocess per 10s	CPU overhead in scraper pod	Eliminated
PushGateway pod	Always running	Only needed for diagnosis app's own metrics
Self-hosted Prometheus	Always running	Replaceable with GCP Managed Prometheus ($0.01/sample after free tier)
Section 11 — Prioritized Action Items
P0 — Immediate (this sprint, <1 week)
Fix CronJob schedule: 0 * * * * → */5 * * * * in manifests/token-engine/cronjob.yaml
Fix concurrent job blindspot: add threading to cost_scraper.py:wait_for_job_start() to handle multiple simultaneous jobs
Align metric units: change cost_scraper to push millicore_seconds and mebibyte_seconds to match diagnosis app labels — enables GCP Monitoring cross-series joins
P1 — Short-term (2-3 weeks)
Direct DB write on job completion: add write_debit_job() call at end of save_results() in cost_scraper.py using existing token_platform module
Replace kubectl polling with kubernetes Python client Watch API
Add job state store: persist {spark_app_id, tenant_id, job_type, started_at, completed_at, status} in the API's tenant DB (new table in bq_internal schema via Liquibase V5)
P2 — Medium-term (3-6 weeks)
Add /internal/jobs/complete webhook to Blooquality API so Spark apps self-report cost at completion
Add OTEL SDK to diagnosis app (highest value; most monitored service) — instrument execute_diagnosis(), JDBC read, Soda scan
Migrate to GKE native metrics for pod CPU/RAM — remove kubectl dependency from cost_scraper
P3 — Long-term (6-12 weeks)
Full OTEL pipeline across profiling and remediation apps
Replace self-hosted Prometheus + PushGateway with GCP Managed Prometheus
Build unified GCP Monitoring dashboard using single OTEL metric schema
Implement Spark Operator webhook controller as permanent replacement for cost_scraper
Section 12 — Final Recommendation
The current monitoring architecture introduces a 60+ minute observability latency, processes only one job at a time, maintains two incompatible metric schemas, and requires a full Kubernetes cluster + Spark job to validate any monitoring change. It is not suitable for the operational tempo required by a multi-tenant data quality platform running concurrent profiling/diagnosis/remediation pipelines.

The root cause is an architectural mismatch: business workflow tracking (cost accounting, token debits, job lifecycle) is being implemented as infrastructure monitoring (Prometheus metrics, kubectl polling, time-series scraping). These concerns require different tools.

The recommended path forward is a phased migration:

Week 1: CronJob schedule fix (P0.1) + concurrent job threading (P0.2) — reduces worst-case latency from 60 min to 5 min with no new infrastructure
Weeks 2-3: Direct DB write on job completion (P1.4) — eliminates the PVC, CronJob, and 5-minute residual delay; reduces to <1 second
Weeks 3-5: Kubernetes Watch API (P1.5) + OTEL on diagnosis app (P2.8) — eliminates kubectl subprocess dependency and adds real distributed tracing
Month 2+: Job completion webhook in API (P2.7) + GKE native metrics (P2.9) — fully event-driven, zero polling, zero idle monitoring infrastructure
After Phase 1+2, the full monitoring validation cycle drops from 2-3 hours to under 10 minutes. The final architecture requires zero always-running monitoring pods, uses GKE-native and OTEL-native observability, and is fully unit-testable without a live Kubernetes cluster.

Critical Files to Modify
File	Change
cost_scraper/cost_scraper.py	Threading, direct DB write, kubernetes client
cost_scraper/Dockerfile	Remove kubectl, add kubernetes pip package
manifests/token-engine/cronjob.yaml	Schedule */5 * * * *, eventual deletion
manifests/rbac.yaml	Add metrics.k8s.io API group
manifests/cost-scraper/deployment.yaml	Add TOKEN_DB_* env vars
token_platform/token_engine.py	Add --once / backfill-only mode
blooquality-api-j: new InternalJobController.java	Completion webhook endpoint
blooquality-diagnosis/main.py	OTEL instrumentation + completion webhook call
blooquality-profiling/main.py	OTEL instrumentation + completion webhook call
blooquality-remediation/main.py	OTEL instrumentation + completion webhook call
Verification Plan
P0 verification: after CronJob schedule change, submit a test job and confirm token_transactions row appears within 5 min of job completion
P1 verification: after direct DB write, confirm row appears in token_transactions within 5 seconds of cost_scraper detecting job completion; verify ledger_written=True in CSV backup
P2 webhook verification: submit a job via API, confirm /internal/jobs/complete fires, confirm row in tenant DB bq_internal job table and spark_tokens.token_transactions
OTEL verification: check GCP Cloud Trace for traces from diagnosis jobs with tenant_id attribute; verify spans for JDBC read and Soda scan are present
Regression check: run make logs-scraper after changes; confirm no orphan warnings for valid tenant jobs; run token_api balance endpoint and confirm balance decreases after job completion