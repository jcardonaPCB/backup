"""Scrapes per-executor consumption from the Spark REST API (driver-local UI).

The Spark driver exposes an HTTP REST API at http://localhost:{SPARK_UI_PORT}/api/v1/...
that returns rich per-executor metrics collected by the Spark scheduler — GC time,
task durations, shuffle bytes, memory — without any cgroup access (executors run in
separate K8s pods whose cgroups are not visible to the driver).

All errors are swallowed and logged as warnings so a missing UI never aborts reporting.
"""

import logging
import os
from dataclasses import dataclass
from typing import Optional

import requests

log = logging.getLogger(__name__)

_SPARK_UI_TIMEOUT_S = int(os.getenv("SPARK_UI_TIMEOUT_S", "5"))


@dataclass
class ExecutorStats:
    count: int                       # worker executors only (driver excluded)
    total_cores: int                 # sum of allocated cores
    max_memory_mib: int              # sum of JVM heap limit per executor (MiB)
    memory_used_mib: int             # sum of storage memory currently used (MiB)
    disk_used_mib: int               # sum of RDD spill to disk (MiB)
    total_task_duration_ms: int      # sum of all task wall-clock durations — compute work proxy
    total_gc_time_ms: int            # sum of GC time across all tasks
    total_tasks: int                 # completed + failed
    failed_tasks: int
    total_input_bytes: int           # bytes read from storage (JDBC/HDFS)
    total_shuffle_read_bytes: int
    total_shuffle_write_bytes: int

    def to_dict(self) -> dict:
        return {
            "count":                 self.count,
            "totalCores":            self.total_cores,
            "maxMemoryMib":          self.max_memory_mib,
            "memoryUsedMib":         self.memory_used_mib,
            "diskUsedMib":           self.disk_used_mib,
            "totalTaskDurationMs":   self.total_task_duration_ms,
            "totalGcTimeMs":         self.total_gc_time_ms,
            "totalTasks":            self.total_tasks,
            "failedTasks":           self.failed_tasks,
            "totalInputBytes":       self.total_input_bytes,
            "totalShuffleReadBytes": self.total_shuffle_read_bytes,
            "totalShuffleWriteBytes":self.total_shuffle_write_bytes,
        }


def _ui_base_url(spark_context) -> str:
    """Return the driver-local Spark UI base URL.

    Tries the JVM-reported URL first (handles dynamic port assignment when 4040
    is already taken). Falls back to localhost:4040 if the UI metadata is not
    accessible (e.g. UI disabled — the subsequent REST call will fail cleanly).
    """
    try:
        url = spark_context._jsc.sc().uiWebUrl().getOrElse("")
        if url:
            return url.rstrip("/")
    except Exception:
        pass
    return "http://localhost:4040"


def collect_executor_metrics(spark_context) -> Optional[ExecutorStats]:
    """Query the Spark REST API and aggregate per-executor consumption.

    Returns None if the UI is unavailable or returns no worker executors.
    The caller must treat None as "metrics not available", not as an error.
    """
    try:
        app_id  = spark_context.applicationId
        base    = _ui_base_url(spark_context)
        url     = f"{base}/api/v1/applications/{app_id}/executors"

        log.debug("Scraping executor metrics  url=%s", url)
        resp = requests.get(url, timeout=_SPARK_UI_TIMEOUT_S)
        resp.raise_for_status()

        # The API returns driver + all worker executors; exclude driver.
        workers = [e for e in resp.json() if e.get("id") != "driver"]
        if not workers:
            log.debug("collect_executor_metrics: no worker executors in API response")
            return None

        def _mib(key: str) -> int:
            return sum(e.get(key, 0) for e in workers) // (1024 * 1024)

        def _sum(key: str) -> int:
            return sum(e.get(key, 0) for e in workers)

        stats = ExecutorStats(
            count=len(workers),
            total_cores=_sum("totalCores"),
            max_memory_mib=_mib("maxMemory"),
            memory_used_mib=_mib("memoryUsed"),
            disk_used_mib=_mib("diskUsed"),
            total_task_duration_ms=_sum("totalDuration"),
            total_gc_time_ms=_sum("totalGCTime"),
            total_tasks=_sum("totalTasks"),
            failed_tasks=_sum("failedTasks"),
            total_input_bytes=_sum("totalInputBytes"),
            total_shuffle_read_bytes=_sum("totalShuffleRead"),
            total_shuffle_write_bytes=_sum("totalShuffleWrite"),
        )

        log.info(
            "Executor metrics recopilados: %d executors | cores=%d | maxMemMib=%d "
            "| tasks=%d (failed=%d) | gcMs=%d | shuffleReadBytes=%d",
            stats.count, stats.total_cores, stats.max_memory_mib,
            stats.total_tasks, stats.failed_tasks, stats.total_gc_time_ms,
            stats.total_shuffle_read_bytes,
        )
        return stats

    except Exception as exc:
        log.warning(
            "collect_executor_metrics: no se pudo obtener métricas de executors (non-fatal): %s",
            exc,
        )
        return None
