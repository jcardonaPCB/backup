# CDC Architecture Upgrade — Backlog

> **Created:** 2026-06-12  
> **Last updated:** 2026-07-03 — Phase 1 complete; Phase 2 O(f) compute + upsert write path shipped; GCS Diagnosis Registry added (Epic 10), later merged with the external failed-records source into a single field; single-join corrected-df + eager checkpoint + no-op audit filter + read/write partition tuning (P1-P5) shipped; all config migrated to AppSettings/pydantic-settings (.env-backed, JOBS_-prefixed aliases for GCS paths).  
> **Owner:** BlooQuality Platform
> **Driver:** JDBC full-scan on a 2-vCPU PostgreSQL is the end-to-end bottleneck for hundreds of millions of rows. This upgrade removes the source DB from the hot read path entirely.

---

## Problem Statement

The current architecture scans `tenant_data.*` tables through JDBC on every run. At hundreds of millions of rows on a `2 vCPU / 8 GB / 84 GB HDD` database this creates three compounding problems:

1. **I/O bound reads.** The current read path (`read_table_partitioned` in `app/service/spark.py`) issued ~100 non-sargable hash-bucket predicates — **N concurrent full scans** of a 1M-row table on 2 vCPUs. **✅ Fixed (2026-06-23):** `read_table_single_scan` replaces the N-scan path; `load_source_data` now uses it, reducing JDBC reads to 1 per run. CDC (Epic 3.2) then removes the source read entirely.
2. **Write contention.** Both the source scan and `bq_versioned_tables` writes share the same Postgres instance. The DB becomes a serialisation point for the whole job.
3. **No incremental processing.** Every run re-reads the entire table to find changed rows, even when only 0.1 % of records changed.

The DB upsize (`db-custom-8-32768` on SSD) removes the immediate ceiling and buys headroom. The CDC upgrade removes the ceiling permanently.

---

## Target Architecture

```
PostgreSQL WAL
    │  Datastream (managed CDC, no polling)
    ▼
GCS bucket  gs://blooquality-cdc/{tenant}/{table}/
    │  Avro files partitioned by commit timestamp
    ▼
SparkService.read_table_cdc()   ← NEW — reads GCS, not Postgres
    │  processes ONLY changed rows since last watermark
    ▼
DataRemediator  (unchanged interface)
    │
    ▼
bq_versioned_tables.{table}_fixed   ← single canonical table, O(f) incremental upsert (NET-NEW — see Epic 5)
bq_results.r_control / remediation  ← unchanged
```

**What changes:** the read path.  
**What does not change:** remediation rules, versioning, audit writes, metrics, AI functions, the Spark cluster.

---

## Epics & Items

Priority tiers: **P0** = must-have for CDC to work · **P1** = needed for production quality · **P2** = nice-to-have / future

---

### Epic 1 — GCP Infrastructure (prerequisite)

| # | Item | Priority | Notes |
|---|------|----------|-------|
| 1.1 | **Provision Cloud SQL with logical replication enabled** (`cloudsql.logical_decoding=on`, `wal_level=logical`). This is required by Datastream. | P0 | One-time Cloud SQL flag; requires instance restart. Confirm with DBA. |
| 1.2 | **Create Datastream source connection profile** pointing at the Cloud SQL instance (Cloud SQL Socket Factory or private IP). | P0 | IAM: Datastream service account needs `cloudsql.instances.connect`. |
| 1.3 | **Create Datastream destination connection profile** pointing at GCS bucket `gs://blooquality-cdc/`. | P0 | IAM: `storage.objects.create`, `storage.objects.get` on the bucket. |
| 1.4 | **Create Datastream stream** per tenant, scoped to `tenant_data.*` tables. Output format: **Avro with unified schema**. Backfill mode: `AUTOMATIC` (full-table backfill on stream creation, then live CDC). | P0 | One stream per tenant. Objects land at `gs://blooquality-cdc/{tenant}/{table}/`. |
| 1.5 | **Create GCS lifecycle rule** on the CDC bucket: delete Avro files older than 30 days. Raw CDC events are throw-away after they are consumed and the `_fixed` upsert is committed. | P1 | Prevents unbounded bucket growth. |
| 1.6 | **DB upsize: Cloud SQL `db-custom-8-32768` on PD-SSD 500 GB** (interim, before CDC is live). This eliminates the immediate bottleneck while the CDC pipeline is built. | P0 | See `docs/INFRA.md`. Without this the job remains slow throughout the CDC build period. |

---

### Epic 2 — Watermark Store

CDC processing needs to track "which events have already been applied" to avoid full-reprocessing on each run.

| # | Item | Priority | Notes |
|---|------|----------|-------|
| 2.1 | **Add `bq_results.cdc_watermark` table**: `(tenant TEXT, table_name TEXT, last_processed_ts TIMESTAMPTZ, last_run_id UUID, updated_at TIMESTAMPTZ)`. PK on `(tenant, table_name)`. | P0 | Single row per table, upserted at the end of each successful run. ⚠️ **No `schema.sql` exists in the repo** — confirm the canonical DDL home (migrations dir / `schema.sql` / applied manually) before this and 6.1. |
| 2.2 | **Add `WatermarkService`** in `app/service/watermark.py`: `get(tenant, table) -> datetime | None` and `set(tenant, table, ts, run_id)` via psycopg2. | P0 | Tiny class, no Spark dependency. |
| 2.3 | **Wire `WatermarkService` into DI container** (`app/di/container.py`) as a singleton. | P0 | |
| 2.4 | **Handle cold-start (no watermark row):** first run reads all Avro files under the table prefix (the Datastream backfill). Subsequent runs read only files with `metadata.source_timestamp > last_processed_ts`. | P0 | The Datastream backfill is the "copy full table once" step — replaces the current first-run JDBC snapshot in `upsert_remediated_table`. |

---

### Epic 3 — GCS / Avro Reader

| # | Item | Priority | Notes |
|---|------|----------|-------|
| 3.1 | **Add `spark-avro` JAR** to `ivy.xml` (`org.apache.spark:spark-avro_2.13:4.0.1`). Datastream Avro output requires this to read unified-schema Avro files. | P0 | Add to `ivy.xml` alongside the existing PostgreSQL JARs. |
| 3.2 | **Add `SparkService.read_table_cdc(tenant, table_name, since_ts=None) -> DataFrame`** in `app/service/spark.py`. Reads `gs://blooquality-cdc/{tenant}/{table_name}/` for files with `metadata.source_timestamp > since_ts` (or all files if `since_ts` is None). Filters out `DELETE` change events (or exposes them separately). Returns a DataFrame with the same column shape as the source table, plus `_cdc_op` (INSERT/UPDATE/DELETE) and `_cdc_source_ts`. | P0 | Keep the JDBC path untouched — `read_table_cdc` is additive. |
| 3.3 | **Deduplicate CDC events within the batch.** Datastream delivers at-least-once; the same PK may appear multiple times in one GCS prefix partition. Keep the event with the latest `_cdc_source_ts` per PK. | P0 | A `dropDuplicates` + `Window(partitionBy=pk, orderBy=_cdc_source_ts desc)` in `read_table_cdc`. |
| 3.4 | **Handle schema evolution.** Datastream Avro files carry the schema at the time of capture. Add a `mergeSchema=true` read option (Spark Avro supports this) so new columns added to the source table do not break the reader. Log a warning when a new column is detected so the rules config can be reviewed. | P1 | Avro unified schema from Datastream already merges across files; this is a safety net. |
| 3.5 | **Unit tests for `read_table_cdc`** in `tests/test_optimizations.py` (or a new `tests/test_cdc_reader.py`): verify dedup logic, watermark filtering, empty-batch short-circuit. Use local Avro fixture files — no GCS needed. | P1 | |

---

### Epic 4 — Remediation Engine CDC Branch

| # | Item | Priority | Notes |
|---|------|----------|-------|
| 4.1 | **Add `Source.readMode: Literal["jdbc", "cdc"] = "jdbc"`** in `app/dto/app_dto.py`. When `"cdc"` the engine reads from GCS; when `"jdbc"` (default) uses the existing JDBC path. This lets tables migrate one-by-one. | P0 | Wire via the existing `params/*.json` per-source blocks. |
| 4.2 | **Branch `load_source_data` in `app/remediation.py`**: if `source.readMode == "cdc"` → call `spark_service.read_table_cdc(tenant, table, since_ts=watermark.get(...))`. Downstream (diagnostic rules, remediation rules, versioning) is unchanged — they see the same DataFrame interface. | P0 | The DataFrame must have the same column names as the JDBC path; strip CDC metadata columns (`_cdc_op`, `_cdc_source_ts`) before passing to rules, or add them to the schema allowlist in diagnostic guards. |
| 4.3 | **Advance watermark after a successful run.** At the end of `run_complete_remediation`, if `readMode == "cdc"` and the run succeeded, call `watermark.set(tenant, table, max(_cdc_source_ts), run_id)`. Roll back (do not advance) if the run failed — next run will re-process the batch. | P0 | Idempotency guarantee: a failed run leaves the watermark untouched, so re-running picks up the same events. |
| 4.4 | **Short-circuit empty CDC batches.** If `read_table_cdc` returns 0 rows (no changes since last watermark), log an info message and skip the source without writing `r_control` / versioned table. Avoids spurious "0 records remediated" audit rows. | P1 | |
| 4.5 | **Handle DELETE events.** Rows deleted in the source should be reflected in `{table}_fixed` (mark as deleted or hard-delete). Define the policy: soft-delete (add `_deleted_at` column to `_fixed`) or hard-delete (`DELETE FROM _fixed WHERE id = ...`). | P1 | Currently `upsert_remediated_table` has no DELETE handling — it only inserts/updates. Decide policy before CDC goes live on tables with high delete rates. |

---

### Epic 5 — Incremental Upsert Versioning (Exposure Model A — single canonical `{table}_fixed`)

> ✅ **Shipped 2026-06-23:** `_build_corrected_df` and `upsert_remediated_table` are now implemented in `app/versioning.py`. The f-row corrected DataFrame is built via pivot + COALESCE JOIN scoped to `df_bad`; the upsert writes to a staging table then `INSERT … ON CONFLICT (pk) DO UPDATE` into `bq_versioned_tables.{base}_fixed`. `create_remediated_table` (full-copy `_fixed_vN`) is retained but no longer called on the main remediation path.

> **Exposure Model A (chosen):** maintain **one** canonical table `bq_versioned_tables.{base}_fixed` keyed by the resolved identifier — **not** a new `_fixed_vN` copy per run. Consumers always read the canonical table; each run only upserts the **f** corrected rows. Write + storage scale with **f** (rows needing remediation), not **N** (total rows). This is the write-side of the O(f) model — it pairs with the O(f) compute in 9.4 and the converged write path in 9.5.

| # | Item | Priority | Notes |
|---|------|----------|-------|
| 5.0 | ✅ **`upsert_remediated_table` in `app/versioning.py` (Exposure A) — implemented 2026-06-23.** Writes f corrected rows to `{base}_fixed_staging` (overwrite), then `INSERT … ON CONFLICT (pk) DO UPDATE` into `bq_versioned_tables.{base}_fixed`. Drops staging after upsert. | P0 | ✅ **Shipped.** `create_remediated_table` (full-copy) no longer called on main path. Same write path as 9.5. |
| 5.1 | **No JDBC "first run" snapshot needed for `readMode == "cdc"`.** The Datastream `AUTOMATIC` backfill seeds the canonical table (see 5.4) — the first CDC batch already contains all rows from the point of stream creation. Keep the existing full-copy path only as the one-time JDBC backfill (5.4), then switch to upsert. | P1 | Conditional on `source.readMode`. |
| 5.2 | ✅ **`_build_corrected_df` — implemented 2026-06-23.** Deduplicates the audit (highest `rule_id` per `(pk, column)`), registers `df_bad` and the pivot as temp views (`_corr_source`, `_corr_remediation`), builds a COALESCE SELECT over only the f-row subset, adds `_remediation_run_id` / `_remediation_timestamp` metadata columns. Returns a lazy df_corr scoped to df_bad. | P0 | ✅ **Shipped.** Unit tests in `tests/test_of_flow.py`. Integration test (5.3) still pending. |
| 5.3 | **Add integration test: cold-start backfill → upsert → advance watermark → second batch → incremental upsert.** Assert the canonical table converges to the same state as a full recompute. Use a local Postgres and mock Avro files. | P1 | Highest-value test for production confidence. Pending. |
| 5.4 | 🔄 **One-time canonical backfill (Exposure A prerequisite) — DDL written, not yet applied.** DDL: `CREATE TABLE … LIKE tenant_data.{table} INCLUDING DEFAULTS; ALTER TABLE … ADD CONSTRAINT … PRIMARY KEY (pk); INSERT … ON CONFLICT (pk) DO NOTHING;`. **JDBC mode:** run this once per source table, then switch to upsert. **CDC mode:** Datastream AUTOMATIC backfill is this step (ref 5.1). | P0 | 🔄 **DDL ready** — must be applied by DBA before `upsert_remediated_table` can run in production. Unblocks 5.0 in prod. |

---

### Epic 6 — Observability & Safety

| # | Item | Priority | Notes |
|---|------|----------|-------|
| 6.1 | **CDC lag metric.** Log `now() - max(_cdc_source_ts)` for each batch as `cdc_lag_seconds` in `r_control` (or `r_metrics_detail`). Alert if lag exceeds threshold (e.g. 2 hours) — it means Datastream is backlogged or the stream is paused. | P1 | Add a column to `r_control` (see 2.1 note re: DDL home) and to `MetricsCalculator.CONTROL_SCHEMA` in `app/metrics.py`. |
| 6.2 | **Stale-data guard.** If the watermark is older than `MAX_CDC_STALENESS_HOURS` (env, default 48) and `readMode == "cdc"`, log a warning and optionally fall back to JDBC full-scan for that run to avoid operating on stale remediation state. | P2 | Edge case: Datastream paused for maintenance. |
| 6.3 | **Datastream stream health check** before the Spark job starts (or as a pre-flight in the K8s job spec): call the Datastream API to confirm the stream is `RUNNING` (not `PAUSED` / `NOT_STARTED`). Fail fast rather than silently processing zero events. | P1 | Can be a simple `curl` in the K8s init container or a pre-check in `main.py`. |
| 6.4 | **GCS bucket monitoring:** alert if CDC bucket size grows faster than the lifecycle rule drains it. Runaway Avro accumulation = Datastream writing faster than jobs are consuming (e.g. job stopped running). | P2 | GCS bucket metrics in Cloud Monitoring. |

---

### Epic 7 — Parallel Validation & Cutover

| # | Item | Priority | Notes |
|---|------|----------|-------|
| 7.1 | **Shadow run:** run JDBC mode and CDC mode in parallel on the same source for 2–3 days. Compare `r_control.total_transformed`, `success_rate`, and the `_fixed` table row counts. Differences expose dedup bugs, watermark off-by-one errors, or DELETE handling gaps. | P0 | Gate CDC promotion on this passing. |
| 7.2 | **Canary cutover per source.** Promote tables to `readMode: "cdc"` one at a time, starting with the smallest / least-critical. Keep JDBC path fully operational until all sources pass validation. | P0 | `Source.readMode` field in `params/*.json` is the canary control. |
| 7.3 **Full cutover:** set `readMode: "cdc"` on all sources. Decommission the full JDBC scan calls (but keep the code — edge-case fallback). Update `DB_MAX_CONCURRENCY` comments to reflect writes-only load on the DB. | P1 | |
| 7.4 | **DB downscale.** Once CDC is live and the DB serves only `bq_results` writes (no source scans), the DB can be right-sized to `db-custom-4-16384` SSD — half the cost of the interim 8-vCPU machine. Validate DB CPU stays < 50% under write-only load before downscaling. | P2 | Future cost optimisation; do not rush before CDC is proven stable. |

---

### Epic 8 — Delta Lake / Iceberg (optional upgrade)

These items add native time-travel and ACID semantics on top of the GCS landing zone. Not required for CDC to work, but become relevant at very high event rates or if audit requirements demand point-in-time table snapshots without the `_fixed` table.

| # | Item | Priority | Notes |
|---|------|----------|-------|
| 8.1 | **Evaluate Delta Lake vs Apache Iceberg** for `{table}_fixed` persistence on GCS. Delta Lake has better PySpark integration; Iceberg has broader ecosystem support. Decision gates whether the `bq_versioned_tables` schema in Postgres stays as-is or moves to GCS. | P2 | |
| 8.2 | **Prototype: write `_fixed` as a Delta table on GCS** instead of Postgres. `upsert_remediated_table` becomes a `MERGE INTO` on the Delta table. Remove the JDBC write of versioned tables from the hot path. | P2 | Eliminates the largest write bottleneck on the Postgres DB. |
| 8.3 | **Iceberg / Delta time-travel for versioning.** Native time-travel replaces the `_fixed_vN` naming convention. `AS OF VERSION` or `AS OF TIMESTAMP` queries replace version-suffix table lookups. | P2 | |

---

### Epic 9 — Spark Job Algorithmic Optimization (1M-row hot path)

These items are **independent of CDC** but compound with it: they cut compute and write cost on the hot path regardless of read source, and several (9.1 single-scan read, 9.5 stop full-copy versioning) directly de-risk and align with the CDC read/write model. Source of analysis: the 1M-row hot-path teardown of `app/service/spark.py`, `app/remediation.py`, `app/versioning.py`, and `app/metrics.py`.

Priority within this epic: **P0** = low-risk, independently shippable, large win on the *current* JDBC path · **P1** = structural reframe, higher payoff, more risk.

| # | Item | Priority | Notes |
|---|------|----------|-------|
| 9.1 | ✅ **Replace the N-scan hash-bucket read with single-scan + `repartition` — implemented 2026-06-23.** `read_table_single_scan` added to `app/service/spark.py`; `load_source_data` in `app/remediation.py` switched from `read_table_partitioned` to `read_table_single_scan`. Returns a **lazy** DataFrame — the single JDBC scan fires only when `df_bad.count()` is called after `df_bad.persist()`. | P0 | ✅ **Shipped.** `read_table_partitioned` retained for callers that still need it; `load_source_data` no longer calls it. |
| 9.2 | ✅ **Cache `df_bad` and `df_audit`; remove duplicate counts — implemented 2026-06-23.** `df_bad.persist()` called after the diagnostic filter; `df_audit.persist()` called just before the upsert write; both unpersisted promptly. Removed the two internal `count()` calls from `apply_diagnostic_rules`; `filtered_count` computed once after `df_bad.persist()`; `original_count` is a lightweight `COUNT(*)` via `count_rows()`. Full-source `df.cache()` removed. | P0 | ✅ **Shipped.** ~15× recompute multiplier eliminated on the hot path. |
| 9.3 | ✅ **Filter no-op audit rows at emission — shipped 2026-07-02 (as a write-time filter, not at emission).** `apply_remediation_rules` still emits one row per filtered record per rule, but `NOT (old_value <=> new_value)` (null-safe) is applied on `df_audit` right before the `bq_results.remediation` write, dropping exact no-ops. On the measured 1M-row / 38-column benchmark this eliminated a 38M-row / 42-minute write entirely (all rows were no-ops). Metrics are unaffected — computed on the full cached `df_audit` before the filter. | P0 | ✅ Done. `run_complete_remediation` in `app/remediation.py`. |
| 9.4 | ✅ **O(f) f-row subset + run-and-close memory lifecycle — complete 2026-07-02.** *Memory lifecycle (2026-06-23):* `df_bad.persist()` after filter; full-source `df.cache()` removed; all FUN rules (PYTHON_FUN, AI_FUN, AI_ENRICHMENT) operate on `df_bad` (f rows). *Corrected-df rewrite (2026-07-02):* `_build_corrected_df` no longer does a COALESCE JOIN per remediated column (C joins/shuffles — OOM'd at C=38 on a 1M-row source with 6 GB driver heap). Replaced with a single join: `df_rem_pivot` folds into one `map(column → new_value)` per PK via `map_from_entries`/`collect_list`, then one `LEFT JOIN` + `getItem` applies all corrections. Per-task memory is now independent of column count. *Also shipped:* eager `checkpoint()` of `df_corr` right after this join + early `df_bad.unpersist()` (was previously held until after the upsert), namespaced per tenant/run under `CHECKPOINT_PATH`, with non-fatal fallback to the old hold-until-upsert behavior if the checkpoint fails (e.g. filesystem scheme unavailable). | P1 | ✅ Done. `TableVersionManager._build_corrected_df` / `upsert_remediated_table` in `app/versioning.py`; checkpoint orchestration in `app/remediation.py`; `SparkService.set_run_checkpoint_dir`/`cleanup_checkpoint_dir` in `app/service/spark.py`. Verified end-to-end against `demo_bq2` (1M rows, 5 rules, C=38): wall-clock 58-65 min → 12-13 min, zero OOM (previously reproducible on every run). |
| 9.5 | ✅ **Write only the f corrected rows via Exposure A upsert — converges with 5.0 (same write path) — implemented 2026-06-23.** `upsert_remediated_table` writes `df_corr` (f rows) to staging, upserts to `bq_versioned_tables.{base}_fixed`, drops staging. `create_remediated_table` (full N-row `_fixed_vN`) no longer called on main remediation path. | P1 | ✅ **Shipped (= 5.0).** Requires 5.4 one-time backfill per source before production deployment. |
| 9.6 | 🔄 **Semi-join for multi-rule records done; single-pass metrics deferred — partial 2026-06-23.** *Done:* `multi_rule_pks` `collect()` + `.isin(...)` replaced with Spark join (`groupBy → countDistinct → join`), eliminating the driver-side collect+broadcast anti-pattern. *Deferred:* folding the ~6 separate `.collect()` metric passes into a single grouping-sets pass over the cached `df_audit`. | P1 | 🔄 **Semi-join shipped.** Single-pass metrics still pending — the cached `df_audit` is now available (9.2) so this is unblocked. |

---

### Epic 10 — GCS Diagnosis Registry ✅ Shipped 2026-06-23

Traceability and resume capability for interrupted remediation runs. Not in the original backlog — added during Phase 2 implementation.

**GCS layout:**
```
gs://blooprod-infra/quality/diagnosis-failed-records/
  {table}/
    data/                   ← Parquet (df_bad, f non-compliant rows)
    _manifest.json          ← {table, run_id, timestamp, row_count, status, data_path}
```
`status` transitions: `"pending"` (written after fresh diagnosis) → `"remediated"` (written when `output.json` uploads successfully). Configured via `DIAGNOSIS_FAILED_RECORDS_BUCKET` / `JOBS_DIAGNOSIS_FAILED_RECORDS_BUCKET` (`AppSettings.diagnosis_failed_records_bucket`).

**2026-07-03 update:** this used to be two separate settings — an internal resume registry (`DIAGNOSIS_GCS_PATH`, read+write, used to resume this job's own interrupted runs) and a proposed external read-only source (`DIAGNOSIS_FAILED_RECORDS_BUCKET`, for a future diagnosis-only pipeline). They point at the same bucket in practice, so they were merged into the single `diagnosis_failed_records_bucket` field — this job both reads pending manifests (its own resume case, or one left by an external pipeline) and writes them (fresh-diagnosis registration + the `pending`→`remediated` flip). The two-tier "external-first, internal-fallback" priority logic (`_resolve_diagnosis_source`) was removed along with the second field, since there's only one source to check now.

| # | Item | Status | Notes |
|---|------|--------|-------|
| 10.1 | **Write df_bad + `_manifest.json` to GCS after fresh diagnosis.** After `df_bad.persist().count()`, write the f non-compliant rows as Parquet to `{gcs_base}/{table}/data/` and upload `_manifest.json` with `status: "pending"`. Non-fatal — GCS write failure is logged but does not abort the job. | ✅ Done | `run_complete_remediation` in `app/remediation.py`. Controlled by `diagnosis_failed_records_bucket` (`AppSettings`), default `gs://blooprod-infra/quality/diagnosis-failed-records`. |
| 10.2 | **Resume from pending diagnosis.** At the start of each run, `_load_existing_diagnosis(gcs_base, table)` checks for a `_manifest.json` with `status: "pending"`. If found, loads `df_bad` from GCS Parquet and skips the full JDBC scan + filter. Re-running after an interrupted job costs only a GCS read. | ✅ Done | `DataRemediator._load_existing_diagnosis` in `app/remediation.py`. Graceful fallback to fresh diagnosis on any GCS error. |
| 10.3 | **Flag diagnosis as remediated on successful output.json upload.** `_flag_diagnosis_remediated(results, gcs_base)` in `main.py` is called only when `_export_detailed_log_to_json` returns `True` (GCS upload succeeded). Updates `_manifest.json` from `status: "pending"` → `status: "remediated"` with `remediated_at` timestamp. Non-fatal per-source; a failure here does not affect the job exit code. | ✅ Done | `main._flag_diagnosis_remediated`. After remediation, a re-run triggers fresh diagnosis (manifest is no longer `"pending"`). |
| 10.4 | **Unit tests for the registry lifecycle.** `TestLoadExistingDiagnosis` (6 cases) and `TestFlagDiagnosisRemediated` (6 cases) covering: no-manifest, `pending`/`remediated` status gating, GCS exception fallback, correct bucket+blob path, and `status: "remediated"` write. | ✅ Done | `tests/test_of_flow.py`. |

---

## Implementation Roadmap

Sequenced to bank low-risk performance wins on the current JDBC path first, then the structural reframe, then CDC — so every phase is shippable and de-risks the next. Phases 1–2 are pure Spark-job work (no GCP infra); Phases 3+ are the CDC build.

| Phase | Status | Scope | Items | Exit criteria |
|-------|--------|-------|-------|---------------|
| **0 — Headroom** | ❓ Pending infra | Interim DB upsize while everything else is built. | 1.6 | `db-custom-8-32768` PD-SSD live; `DB_MAX_CONCURRENCY` raised to 8. |
| **1 — Quick algorithmic wins** | ✅ **Complete 2026-07-02** | Low-risk, independently shippable; large speedup on the JDBC path. | 9.1 ✅, 9.2 ✅, 9.3 ✅ | Single-scan read (1× I/O) ✅; duplicate counts removed ✅; no-op audit row filter ✅ (shipped as a write-time filter). |
| **2 — Structural reframe (O(f))** | 🔄 **Substantially complete 2026-07-03** | Restructure remediation/versioning/metrics so cost scales with f, not N. Also includes Epic 10 (GCS Diagnosis Registry, unified with the external failed-records bucket). | 9.4 ✅, 9.5 ✅, 9.6 🔄, 5.0 ✅, 5.2 ✅, 5.4 🔄, Epic 10 ✅ | ✅ O(f) run-and-close memory lifecycle; ✅ single-join corrected-df + eager checkpoint (no more C-way OOM); ✅ Exposure A upsert write path (5.0/9.5); ✅ GCS diagnosis registry (internal + external sources unified); 🔄 single-pass metrics (deferred); ❓ 5.4 per-source DDL (DBA action). |
| **3 — CDC infrastructure** | ❌ Not started | GCP prerequisites + readers + watermark store. | Epic 1 (1.1–1.5), Epic 2, Epic 3 | Datastream stream `RUNNING`; `read_table_cdc` reads + dedups Avro with watermark filtering; unit tests green. |
| **4 — CDC engine integration** | ❌ Not started | Wire CDC read path into the remediation engine and versioning. | Epic 4, Epic 5 (5.1, 5.3, remaining) | `readMode: "cdc"` branch works end-to-end on a test source; watermark advances on success, holds on failure; sparse-batch upsert verified (5.3). |
| **5 — Validation & cutover** | ❌ Not started | Parallel shadow runs, canary, full cutover, observability. | Epic 7 (7.1–7.3), Epic 6 | Shadow-run parity within ±0.1 %; sources promoted to CDC one-by-one; CDC lag + stream health monitored. |
| **6 — Cost & platform (later)** | ❌ Not started | Right-size DB once it serves writes only; evaluate lakehouse. | 7.4, Epic 8 | DB CPU < 50 % under write-only load before downscale; Delta/Iceberg decision recorded. |

**Notes on cross-phase coupling:**
- **9.5 and 5.0 are literally the same write path** (Exposure A canonical upsert) — build it once, in whichever phase lands first. Both require the 5.4 one-time backfill to seed `{table}_fixed` and its unique constraint.
- 9.4 (O(f) f-row compute) and 5.0/9.5 (O(f) write) are the two halves of the O(f) model — compute on the f-row subset, upsert only the f corrected rows.
- 9.1 (single-scan read) is the JDBC analogue of 3.2 (`read_table_cdc`); once a source is on CDC its read cost moves off the DB entirely, so 9.1 is the bridge that keeps still-on-JDBC tables fast during the migration window.
- Phases 1–2 require **no GCP infra** and can ship in parallel with Phase 3 provisioning.

### Effort & Calendar Estimate (1 developer + Claude Code Sonnet 4.6)

**Assumptions:** 1 dev-day ≈ 6 focused hours, you driving + Sonnet 4.6 generating/reviewing. Sonnet accelerates code authoring ~2–2.5× but **not** GCP provisioning, DBA maintenance windows, Datastream backfill, or shadow-run calendar time. Assumes codebase familiarity. Excludes Epic 8 (P2, deferred). Estimates reflect the corrected Epic 5 scope (net-new, not "minor adaptations").

| Phase | Items | Active effort (dev-days) | Non-compressible calendar |
|-------|-------|--------------------------|---------------------------|
| 0 — DB upsize | 1.6 | 0.5 | + maintenance window |
| 1 — Quick wins | 9.1 ✅, 9.2 ✅, 9.3 ✅ | ~1.5 spent | — |
| 2 — Structural reframe + GCS Diagnosis (Epic 10) | 9.4 ✅, 9.5 ✅, 9.6 🔄, 5.0 ✅, 5.2 ✅, E10 ✅ | ~5 spent; single-pass metrics (~1–2), 5.4 remaining | + 5.4 DBA window per source |
| 3 — CDC infra | E1, E2, E3 | 8–9 | + Datastream backfill (hrs–days), DBA restart |
| 4 — Engine CDC branch | E4 | 3.5 | + DELETE-policy decision |
| 5 — Incremental upsert (5.1, 5.3 remaining) | E5 remaining | 2–3 | + per-source backfill run |
| 6 — Observability | E6 | 2.5 | — |
| 7 — Validation & cutover | E7 (7.1–7.3) | 2.5 | + shadow run 2–3 days × canary source |

**Totals (updated 2026-07-03):**
- **Spent to date (Phases 1–2 + Epic 10): ~6.5 active dev-days.** Phases 1–2 substantially complete; ~1–2 dev-days of Phase 2 work remaining (single-pass metrics, 5.4 DBA actions).
- **Remaining to CDC (Phases 3–7): ~20–24 active dev-days** with Sonnet 4.6.
- **Realistic remaining calendar: ~7–9 weeks** to first production sources on CDC, assuming ~60–70% dedication and counting non-compressible waits (Datastream provisioning, shadow run calendar, DBA windows).
- **Fast-ROI already shipped:** single-scan read, O(f) memory lifecycle, canonical upsert write path, GCS diagnosis registry. Per-run speedup is measurable before any CDC infra exists.

**Where Sonnet 4.6 helps most:** Epics 2/3/4 (readers, services, DTO, tests), the Epic 9 refactors, DDL — code-dense and well-specified. **Where it barely helps:** Epic 1 (IAM/Datastream/Cloud SQL flags), shadow-run validation (pure calendar), and the DELETE-policy / `schema.sql`-location decisions (your call, not codegen).

---

## Dependencies Map

```
[1.1 logical replication] → [1.4 Datastream stream] → [3.2 read_table_cdc]
[1.6 DB upsize]  ──────────────────────────────────→ (unblocks current job performance)
[2.1 watermark DDL] → [2.2 WatermarkService] → [4.3 advance watermark]
[3.1 spark-avro JAR] → [3.2 read_table_cdc]
[3.2 read_table_cdc] → [4.1 readMode field] → [4.2 branch load_source_data]
[4.2] + [4.3] + [5.2] → [7.1 shadow run] → [7.2 canary cutover] → [7.3 full cutover]
[7.3 full cutover] → [7.4 DB downscale]  (weeks/months later)

[9.1 single-scan read] + [9.2 caching] + [9.3 no-op filter] → [9.4 O(f) f-row projection] → [9.6 single-pass metrics]
[5.4 one-time backfill] → [5.0 canonical upsert]
[9.4 O(f) f-row projection] → [9.5 Exposure-A upsert write] ≡ [5.0 canonical upsert]  (same write path)
[9.1 single-scan read] ──(bridge: keeps JDBC tables fast)──→ [3.2 read_table_cdc]
```

---

## What Is NOT in This Backlog

- Changes to diagnostic / remediation rule DSL — CDC is transparent to the rules engine.
- AI functions (`AI_FUN`) — unchanged; they read from `bq_audited_tables` which is unaffected.
- Custom Python functions (`PYTHON_FUN`) — unchanged.
- CI/CD pipeline — Docker build and GHA workflow are unaffected.
- `output.json` / GCS upload — unchanged.

---

## Acceptance Criteria for "CDC Upgrade Complete"

1. At least one production source running in `readMode: "cdc"` with watermark advancing correctly for 5 consecutive runs.
2. `r_control.cdc_lag_seconds` stays < 3600 (1 hour) in steady state.
3. Shadow-run row counts match JDBC output within ±0.1 %.
4. Source DB CPU stays < 50 % during a job run (writes only, no full scans).
5. GCS CDC bucket size is stable (lifecycle rule draining consumed Avro files).
6. All P0 unit and integration tests passing in CI.
