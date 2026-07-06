"""CRUD sobre bq_catalog.import_jobs."""
from datetime import datetime
from typing import Any, Dict, Optional

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.utils.logger import get_logger

logger = get_logger(__name__)

_DDL = """
CREATE TABLE IF NOT EXISTS {schema}.import_jobs (
    job_id        UUID      PRIMARY KEY DEFAULT gen_random_uuid(),
    connection_id UUID,
    schema_name   TEXT,
    source_table  TEXT      NOT NULL,
    target_table  TEXT      NOT NULL,
    if_exists     TEXT      NOT NULL DEFAULT 'skip',
    status        TEXT      NOT NULL DEFAULT 'pending',
    tenant_id     TEXT      NOT NULL DEFAULT 'default',
    row_count     BIGINT,
    error_msg     TEXT,
    created_at    TIMESTAMP DEFAULT NOW(),
    started_at    TIMESTAMP,
    finished_at   TIMESTAMP
)
"""

_COLS = [
    "job_id", "connection_id", "schema_name", "source_table", "target_table",
    "if_exists", "status", "tenant_id", "row_count", "error_msg",
    "created_at", "started_at", "finished_at",
]


class JobsRepository:

    def __init__(self, catalog_schema: str = "bq_catalog") -> None:
        self.s = catalog_schema

    def ensure_table(self, conn: Connection) -> None:
        conn.execute(text(_DDL.format(schema=self.s)))

    def create(
        self,
        conn: Connection,
        connection_id: Optional[str],
        schema_name: str,
        source_table: str,
        target_table: str,
        if_exists: str,
        tenant_id: str = "default",
    ) -> str:
        result = conn.execute(
            text(
                f"INSERT INTO {self.s}.import_jobs "
                f"(connection_id, schema_name, source_table, target_table, if_exists, tenant_id) "
                f"VALUES (:cid, :schema, :src, :tgt, :ife, :tid) "
                f"RETURNING job_id"
            ),
            {"cid": connection_id, "schema": schema_name, "src": source_table,
             "tgt": target_table, "ife": if_exists, "tid": tenant_id},
        )
        job_id = str(result.fetchone()[0])
        logger.info(f"Job creado: {job_id} ({source_table} → {target_table})")
        return job_id

    def set_running(self, conn: Connection, job_id: str, tenant_id: str = "default") -> None:
        conn.execute(
            text(f"UPDATE {self.s}.import_jobs SET status='running', started_at=NOW() WHERE job_id=:j AND tenant_id=:tid"),
            {"j": job_id, "tid": tenant_id},
        )

    def set_done(self, conn: Connection, job_id: str, row_count: int, tenant_id: str = "default") -> None:
        conn.execute(
            text(f"UPDATE {self.s}.import_jobs SET status='done', row_count=:r, finished_at=NOW() WHERE job_id=:j AND tenant_id=:tid"),
            {"r": row_count, "j": job_id, "tid": tenant_id},
        )

    def set_failed(self, conn: Connection, job_id: str, error_msg: str, tenant_id: str = "default") -> None:
        conn.execute(
            text(f"UPDATE {self.s}.import_jobs SET status='failed', error_msg=:e, finished_at=NOW() WHERE job_id=:j AND tenant_id=:tid"),
            {"e": error_msg[:2000], "j": job_id, "tid": tenant_id},
        )

    def get(self, conn: Connection, job_id: str, tenant_id: str = "default") -> Optional[Dict[str, Any]]:
        result = conn.execute(
            text(f"SELECT {', '.join(_COLS)} FROM {self.s}.import_jobs WHERE job_id=:j AND tenant_id=:tid"),
            {"j": job_id, "tid": tenant_id},
        )
        row = result.fetchone()
        if not row:
            return None
        entry = dict(zip(_COLS, row))
        for k in ("created_at", "started_at", "finished_at"):
            if isinstance(entry.get(k), datetime):
                entry[k] = entry[k].isoformat()
        entry["job_id"] = str(entry["job_id"])
        if entry.get("connection_id"):
            entry["connection_id"] = str(entry["connection_id"])
        return entry
