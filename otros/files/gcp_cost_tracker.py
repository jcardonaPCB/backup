"""
fase1/tracker/gcp_cost_tracker.py
──────────────────────────────────
Tracker de costos GCP extendido con soporte multi-tenant.

Cambios respecto a la versión anterior:
  • Lee los labels token-platform/tenant-id y token-platform/job-type
    de cada SparkApplication pod.
  • Incluye tenant_id y job_type en el CSV de salida.
  • Valida que los jobs tengan tenant_id; los jobs sin label se registran
    en un CSV separado de "jobs huérfanos" para auditoría.
  • El CSV principal es la fuente de verdad que consume el token engine.

Ejecutar: python -m fase1.tracker.gcp_cost_tracker
"""

import json
import io
import os
import subprocess
import logging
from datetime import datetime, timedelta, timezone

import pandas as pd
from google.cloud import monitoring_v3, storage
from google.api_core.exceptions import NotFound, InvalidArgument

from shared.config import cfg

# ─────────────────────────────────────────────────────────────
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)

monitoring_client = monitoring_v3.MetricServiceClient()
storage_client    = storage.Client()

# GCS key para jobs sin tenant_id (auditoría)
GCS_ORPHAN_CSV_KEY = "spark_tracker/orphan_jobs.csv"


# ─────────────────────────────────────────────────────────────
# GCS helpers
# ─────────────────────────────────────────────────────────────

def gcs_read_json(key: str) -> dict:
    blob = storage_client.bucket(cfg.gcs_bucket).blob(key)
    if not blob.exists():
        return {}
    return json.loads(blob.download_as_text())


def gcs_write_json(key: str, data: dict) -> None:
    storage_client.bucket(cfg.gcs_bucket).blob(key).upload_from_string(
        json.dumps(data, indent=2, default=str),
        content_type="application/json",
    )


def gcs_read_csv(key: str) -> pd.DataFrame:
    blob = storage_client.bucket(cfg.gcs_bucket).blob(key)
    if not blob.exists():
        return pd.DataFrame()
    return pd.read_csv(io.BytesIO(blob.download_as_bytes()))


def gcs_append_rows(key: str, new_rows: list[dict]) -> None:
    if not new_rows:
        return
    existing = gcs_read_csv(key)
    new_df   = pd.DataFrame(new_rows)
    combined = pd.concat([existing, new_df], ignore_index=True) if not existing.empty else new_df
    buf = io.StringIO()
    combined.to_csv(buf, index=False)
    storage_client.bucket(cfg.gcs_bucket).blob(key).upload_from_string(
        buf.getvalue(), content_type="text/csv"
    )
    log.info("GCS %s → %d filas nuevas (%d total).", key, len(new_rows), len(combined))


# ─────────────────────────────────────────────────────────────
# Kubernetes: descubrir pods terminados con sus labels
# ─────────────────────────────────────────────────────────────

def run_cmd(cmd: str) -> str:
    result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"kubectl error:\n{result.stderr}")
    return result.stdout


def list_finished_spark_pods() -> tuple[list[dict], list[dict]]:
    """
    Retorna (pods_con_tenant, pods_huerfanos).

    Cada pod es un dict con:
        name, selector, is_driver, start_time, end_time,
        tenant_id, job_type, job_name
    """
    raw    = run_cmd(f"kubectl get pods -n {cfg.k8s_namespace} -o json")
    pods   = json.loads(raw)["items"]
    cutoff = datetime.now(timezone.utc) - timedelta(hours=cfg.lookback_hours)

    with_tenant: list[dict] = []
    orphans: list[dict]     = []

    for pod in pods:
        labels = pod["metadata"].get("labels", {})

        # Solo pods de Spark
        if cfg.LABEL_SPARK_SELECTOR not in labels:
            continue

        # Solo pods terminados
        phase = pod["status"].get("phase", "")
        if phase not in ("Succeeded", "Failed"):
            continue

        end_t = _pod_finish_time(pod)
        if end_t is None or end_t < cutoff:
            continue

        tenant_id = labels.get(cfg.LABEL_TENANT_ID, "").strip()
        job_type  = labels.get(cfg.LABEL_JOB_TYPE, "unknown").strip()
        job_name  = labels.get(cfg.LABEL_JOB_NAME, "").strip()

        record = {
            "name":       pod["metadata"]["name"],
            "selector":   labels[cfg.LABEL_SPARK_SELECTOR],
            "is_driver":  "driver" in pod["metadata"]["name"],
            "start_time": _pod_start_time(pod),
            "end_time":   end_t,
            "tenant_id":  tenant_id,
            "job_type":   job_type,
            "job_name":   job_name,
            "phase":      phase,
        }

        if tenant_id:
            with_tenant.append(record)
        else:
            log.warning("Pod huérfano (sin tenant-id): %s", pod["metadata"]["name"])
            orphans.append(record)

    log.info(
        "Pods terminados: %d con tenant_id, %d huérfanos.",
        len(with_tenant), len(orphans)
    )
    return with_tenant, orphans


def _pod_finish_time(pod: dict) -> datetime | None:
    for cs in pod["status"].get("containerStatuses", []):
        ft = cs.get("state", {}).get("terminated", {}).get("finishedAt")
        if ft:
            return datetime.fromisoformat(ft.replace("Z", "+00:00"))
    return None


def _pod_start_time(pod: dict) -> datetime | None:
    ts = pod["metadata"].get("creationTimestamp")
    return datetime.fromisoformat(ts.replace("Z", "+00:00")) if ts else None


def group_pods_by_selector(pods: list[dict]) -> dict[str, dict]:
    """
    Agrupa pods por spark-app-selector. El tenant_id y job_type
    se toman del driver pod (más confiable que los executors).
    """
    jobs: dict[str, dict] = {}
    for pod in pods:
        sel = pod["selector"]
        if sel not in jobs:
            jobs[sel] = {
                "selector":      sel,
                "driver_pod":    None,
                "executor_pods": [],
                "start_time":    None,
                "end_time":      None,
                "tenant_id":     pod["tenant_id"],
                "job_type":      pod["job_type"],
                "job_name":      pod["job_name"],
                "phase":         pod["phase"],
            }
        j = jobs[sel]

        # Tiempos: mínimo start, máximo end del grupo
        if pod["start_time"] and (j["start_time"] is None or pod["start_time"] < j["start_time"]):
            j["start_time"] = pod["start_time"]
        if pod["end_time"] and (j["end_time"] is None or pod["end_time"] > j["end_time"]):
            j["end_time"] = pod["end_time"]

        # Metadatos del driver tienen prioridad
        if pod["is_driver"]:
            j["driver_pod"] = pod["name"]
            j["tenant_id"]  = pod["tenant_id"] or j["tenant_id"]
            j["job_type"]   = pod["job_type"]  or j["job_type"]
            j["job_name"]   = pod["job_name"]  or j["job_name"]
        else:
            j["executor_pods"].append(pod["name"])

    return jobs


# ─────────────────────────────────────────────────────────────
# Cloud Monitoring: métricas de CPU y RAM por ventana de job
# ─────────────────────────────────────────────────────────────

def query_monitoring(
    metric_type: str,
    start: datetime,
    end: datetime,
    extra_filter: str = "",
    resource_type: str | None = None,
) -> list:
    parts = [f'metric.type="{metric_type}"']
    if resource_type:
        parts.append(f'resource.type="{resource_type}"')
    if extra_filter:
        parts.append(extra_filter)
    try:
        return list(monitoring_client.list_time_series(
            request={
                "name":   f"projects/{cfg.project_id}",
                "filter": " AND ".join(parts),
                "interval": monitoring_v3.TimeInterval(start_time=start, end_time=end),
                "view": monitoring_v3.ListTimeSeriesRequest.TimeSeriesView.FULL,
            }
        ))
    except (NotFound, InvalidArgument) as exc:
        log.warning("query_monitoring falló [%s]: %s", metric_type, exc)
        return []


def fetch_spark_metrics(job: dict) -> dict | None:
    start        = job["start_time"]
    end          = job["end_time"]
    duration_sec = (end - start).total_seconds()
    driver       = job["driver_pod"]
    exec_pods    = job["executor_pods"]
    all_pods     = ([driver] if driver else []) + exec_pods

    padded_start = start - timedelta(minutes=5)
    padded_end   = end   + timedelta(minutes=5)

    ns_filter = f'resource.labels.namespace="{cfg.k8s_namespace}"'

    cpu_series = query_monitoring(
        "prometheus.googleapis.com/container_cpu_usage_seconds_total/counter",
        padded_start, padded_end,
        resource_type="prometheus_target",
        extra_filter=ns_filter,
    )
    mem_series = query_monitoring(
        "prometheus.googleapis.com/container_memory_working_set_bytes/gauge",
        padded_start, padded_end,
        resource_type="prometheus_target",
        extra_filter=ns_filter,
    )

    found = {ts.metric.labels.get("pod") for ts in cpu_series} & set(all_pods)
    if not found:
        log.warning("  Métricas no disponibles aún para selector %s.", job["selector"])
        return None

    def cpu_for(pod: str) -> float:
        best = 0.0
        for ts in cpu_series:
            if ts.metric.labels.get("pod") != pod or not ts.points:
                continue
            pts   = sorted(ts.points, key=lambda p: p.interval.end_time)
            delta = pts[-1].value.double_value - pts[0].value.double_value
            if delta > best:
                best = delta
        return best

    def mem_for(pod: str) -> float:
        best = 0.0
        for ts in mem_series:
            if ts.metric.labels.get("pod") != pod or not ts.points:
                continue
            avg  = sum(p.value.double_value for p in ts.points) / len(ts.points)
            gb_s = (avg / (1024 ** 3)) * duration_sec
            if gb_s > best:
                best = gb_s
        return best

    cpu_d = cpu_for(driver) if driver else 0.0
    mem_d = mem_for(driver) if driver else 0.0
    cpu_e = sum(cpu_for(p) for p in exec_pods)
    mem_e = sum(mem_for(p) for p in exec_pods)

    return {
        "cpu_driver_s":    cpu_d,
        "cpu_exec_s":      cpu_e,
        "mem_driver_gb_s": mem_d,
        "mem_exec_gb_s":   mem_e,
    }


# ─────────────────────────────────────────────────────────────
# Main
# ─────────────────────────────────────────────────────────────

def main() -> None:
    now = datetime.now(timezone.utc)
    log.info("════ Spark Cost Tracker (multi-tenant) — %s ════", now.isoformat())

    processed: dict  = gcs_read_json(cfg.gcs_spark_processed_key)
    finished, orphans = list_finished_spark_pods()
    jobs = group_pods_by_selector(finished)
    log.info("Jobs elegibles: %d", len(jobs))

    # Registrar huérfanos para auditoría (no bloquea el procesamiento)
    if orphans:
        orphan_rows = [{
            "detected_at": now.isoformat(),
            "pod_name":    p["name"],
            "selector":    p["selector"],
            "phase":       p["phase"],
            "end_time":    p["end_time"].isoformat() if p["end_time"] else "",
        } for p in orphans]
        gcs_append_rows(GCS_ORPHAN_CSV_KEY, orphan_rows)
        log.warning("  %d pods huérfanos registrados en %s", len(orphans), GCS_ORPHAN_CSV_KEY)

    new_rows: list[dict]  = []
    updated_processed = dict(processed)

    for selector, job in jobs.items():
        # Deduplicación
        if selector in processed:
            log.info("  %s ya procesado.", selector)
            continue

        if not job["end_time"]:
            continue

        # Esperar al delay de cAdvisor
        age_min = (now - job["end_time"]).total_seconds() / 60
        if age_min < cfg.cadvisor_delay_minutes:
            log.info(
                "  %s terminó hace %.0f min (espera %d min). Próxima ejecución.",
                selector, age_min, cfg.cadvisor_delay_minutes
            )
            continue

        log.info(
            "  Procesando job: selector=%s tenant=%s type=%s",
            selector, job["tenant_id"], job["job_type"]
        )

        metrics = fetch_spark_metrics(job)
        if metrics is None:
            continue

        cpu_s = metrics["cpu_driver_s"] + metrics["cpu_exec_s"]
        mem_s = metrics["mem_driver_gb_s"] + metrics["mem_exec_gb_s"]
        opex_usd = (
            cpu_s * cfg.price_cpu_per_sec
            + mem_s * cfg.price_ram_per_gb_sec
        )
        # tokens_estimated: calculado aquí para logging; el token engine
        # recalcula con la versión canónica del token_value_usd del momento.
        tokens_estimated = round(opex_usd / cfg.token_value_usd, 4) if opex_usd > 0 else 0

        duration_s = (job["end_time"] - job["start_time"]).total_seconds()

        row = {
            # Identificación
            "processed_at":  now.isoformat(),
            "selector":      selector,
            "tenant_id":     job["tenant_id"],
            "job_type":      job["job_type"],
            "job_name":      job["job_name"],
            "phase":         job["phase"],
            # Pods
            "driver_pod":    job["driver_pod"] or "",
            "executor_pods": ",".join(job["executor_pods"]),
            # Tiempos
            "start_time":    job["start_time"].isoformat() if job["start_time"] else "",
            "end_time":      job["end_time"].isoformat(),
            "duration_sec":  round(duration_s, 1),
            # Métricas de infraestructura
            "cpu_total_s":           round(cpu_s, 4),
            "mem_total_gb_s":        round(mem_s, 4),
            "driver_cpu_s":          round(metrics["cpu_driver_s"], 4),
            "driver_mem_gb_s":       round(metrics["mem_driver_gb_s"], 4),
            "executor_cpu_s":        round(metrics["cpu_exec_s"], 4),
            "executor_mem_gb_s":     round(metrics["mem_exec_gb_s"], 4),
            # Costos
            "opex_usd":              round(opex_usd, 8),
            "tokens_estimated":      tokens_estimated,
            # Procesamiento de tokens (lo completa el token engine)
            "ledger_written":        False,
        }
        new_rows.append(row)

        updated_processed[selector] = {
            "processed_at": now.isoformat(),
            "end_time":     job["end_time"].isoformat(),
            "tenant_id":    job["tenant_id"],
        }

        log.info(
            "    CPU=%.2fs MEM=%.2f GB·s OPEX=$%.6f tokens≈%.2f",
            cpu_s, mem_s, opex_usd, tokens_estimated
        )

    gcs_append_rows(cfg.gcs_spark_csv_key, new_rows)

    if updated_processed != processed:
        gcs_write_json(cfg.gcs_spark_processed_key, updated_processed)

    log.info("════ Tracker completado: %d nuevos jobs ════", len(new_rows))


if __name__ == "__main__":
    main()
