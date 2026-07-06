"""Ingesta: import asíncrono, polling de jobs, registro y estado.

Flujo de import:
  1. create_import_job → verifica política if_exists → crea job (pending)
                       → lanza thread → retorna job_id (202)
  2. Thread: pending → running → done | failed
  3. job_status → lee bq_catalog.import_jobs → retorna estado actual
"""
import json
import threading
from datetime import datetime
from typing import Any, Dict, List, Optional

import pandas as pd
import sqlalchemy
from sqlalchemy import text

from app.repositories.jobs_repo import JobsRepository
from app.services.connector import build_external_engine, build_mongodb_client, get_source_table_ref
from app.utils.logger import get_logger

logger = get_logger(__name__)

BATCH_SIZE = 500
_JSON_TYPES = (dict, list)

_REGISTRY_DDL = """
CREATE TABLE IF NOT EXISTS {schema}.table_registry (
    id              SERIAL    PRIMARY KEY,
    source_engine   TEXT      NOT NULL,
    source_host     TEXT,
    source_database TEXT      NOT NULL,
    source_schema   TEXT,
    source_table    TEXT      NOT NULL,
    target_table    TEXT      NOT NULL,
    tenant_id       TEXT      NOT NULL DEFAULT 'default',
    status          TEXT      NOT NULL DEFAULT 'IMPORTED',
    row_count       BIGINT,
    imported_at     TIMESTAMP DEFAULT NOW(),
    last_viewed_at  TIMESTAMP,
    notes           TEXT,
    CONSTRAINT uq_table_registry_source
        UNIQUE (tenant_id, source_engine, source_database, source_schema, source_table)
)
"""


class IngestionService:

    def __init__(
        self,
        catalog_schema: str = "bq_catalog",
        data_schema: str = "tenant_data",
    ) -> None:
        self.s = catalog_schema
        self.data = data_schema
        self._jobs = JobsRepository(catalog_schema=catalog_schema)

    # ------------------------------------------------------------------
    # create_import_job — entry point (returns 202)
    # ------------------------------------------------------------------

    def create_import_job(
        self,
        internal_engine: sqlalchemy.engine.Engine,
        source_config,
        schema_name: str,
        source_table: str,
        target_table: str,
        if_exists: str,
        tenant_id: str = "default",
    ) -> Dict[str, Any]:
        """Creates a job record and dispatches async execution. Returns job metadata."""
        with internal_engine.begin() as conn:
            self._jobs.ensure_table(conn)
            conn.execute(text(_REGISTRY_DDL.format(schema=self.s)))

            existing = self._check_registry(conn, source_config, schema_name, source_table, tenant_id)
            if existing and if_exists == "skip":
                return {"_skipped": True, "registry": existing}

            job_id = self._jobs.create(
                conn,
                connection_id=None,
                schema_name=schema_name,
                source_table=source_table,
                target_table=target_table,
                if_exists=if_exists,
                tenant_id=tenant_id,
            )

        threading.Thread(
            target=self._execute_job,
            args=(internal_engine, source_config, job_id, schema_name, source_table, target_table, if_exists, tenant_id),
            daemon=True,
        ).start()

        return {"job_id": job_id, "status": "pending"}

    # ------------------------------------------------------------------
    # job_status
    # ------------------------------------------------------------------

    def job_status(self, internal_engine: sqlalchemy.engine.Engine, job_id: str, tenant_id: str = "default") -> Optional[Dict[str, Any]]:
        with internal_engine.connect() as conn:
            return self._jobs.get(conn, job_id, tenant_id)

    # ------------------------------------------------------------------
    # get_registry
    # ------------------------------------------------------------------

    def get_registry(self, internal_engine: sqlalchemy.engine.Engine, tenant_id: str = "default") -> List[Dict[str, Any]]:
        with internal_engine.connect() as conn:
            result = conn.execute(
                text(
                    f"SELECT id, source_engine, source_host, source_database, source_schema, "
                    f"source_table, target_table, status, row_count, imported_at, last_viewed_at, notes "
                    f"FROM {self.s}.table_registry WHERE tenant_id=:tid ORDER BY imported_at DESC"
                ),
                {"tid": tenant_id},
            )
            cols = list(result.keys())
            rows = []
            for row in result.fetchall():
                entry = dict(zip(cols, row))
                for k in ("imported_at", "last_viewed_at"):
                    if isinstance(entry.get(k), datetime):
                        entry[k] = entry[k].isoformat()
                rows.append(entry)
        return rows

    # ------------------------------------------------------------------
    # update_status
    # ------------------------------------------------------------------

    def update_status(
        self, internal_engine: sqlalchemy.engine.Engine, target_table: str, status: str, tenant_id: str = "default"
    ) -> bool:
        ts_col = "last_viewed_at" if status == "VIEWED" else "imported_at"
        with internal_engine.begin() as conn:
            result = conn.execute(
                text(
                    f"UPDATE {self.s}.table_registry "
                    f"SET status=:s, {ts_col}=NOW() WHERE target_table=:t AND tenant_id=:tid"
                ),
                {"s": status, "t": target_table, "tid": tenant_id},
            )
        return result.rowcount > 0

    # ------------------------------------------------------------------
    # Internal: execute job (runs in thread)
    # ------------------------------------------------------------------

    def _execute_job(
        self,
        internal_engine,
        source_config,
        job_id: str,
        schema_name: str,
        source_table: str,
        target_table: str,
        if_exists: str,
        tenant_id: str = "default",
    ) -> None:
        with internal_engine.begin() as conn:
            self._jobs.set_running(conn, job_id, tenant_id)

        try:
            if source_config.engine_type == "mongodb":
                row_count = self._import_mongodb(
                    source_config, internal_engine, source_table, target_table, if_exists
                )
            else:
                row_count = self._import_sql(
                    source_config, internal_engine, schema_name, source_table, target_table, if_exists
                )

            with internal_engine.begin() as conn:
                self._upsert_registry(conn, source_config, schema_name, source_table, target_table, row_count, tenant_id)
                self._jobs.set_done(conn, job_id, row_count, tenant_id)

            logger.info(f"Job {job_id} completado: {row_count} filas → {target_table}")

        except Exception as exc:
            logger.exception(f"Job {job_id} fallido")
            with internal_engine.begin() as conn:
                self._jobs.set_failed(conn, job_id, str(exc), tenant_id)

    # ------------------------------------------------------------------
    # SQL import
    # ------------------------------------------------------------------

    def _import_sql(self, source_config, target_engine, schema_name, source_table, target_table, if_exists) -> int:
        table_ref = get_source_table_ref(source_config.engine_type, schema_name, source_table)
        src_engine = build_external_engine(source_config)
        row_count = 0
        is_first = True
        dest = f"{self.data}.{target_table}"

        # pd.read_sql / df.to_sql son incompatibles con pandas 2.x + SQLAlchemy 1.4:
        # pandas llama .cursor() sobre el engine/connection, que SA 1.4 no expone.
        # Se usa SQLAlchemy puro para leer en batches y escribir con INSERT.
        with src_engine.connect() as src_conn:
            meta = src_conn.execute(sqlalchemy.text(f"SELECT * FROM {table_ref} LIMIT 0"))
            columns = list(meta.keys())
            offset = 0
            while True:
                result = src_conn.execute(
                    sqlalchemy.text(f"SELECT * FROM {table_ref} LIMIT :lim OFFSET :off"),
                    {"lim": BATCH_SIZE, "off": offset},
                )
                rows = result.fetchall()
                if not rows:
                    break
                chunk = self._normalize(pd.DataFrame([list(r) for r in rows], columns=columns))
                records = chunk.to_dict(orient="records")
                with target_engine.begin() as dst:
                    if is_first:
                        if if_exists == "overwrite":
                            dst.execute(sqlalchemy.text(f"DROP TABLE IF EXISTS {dest}"))
                        col_defs = ", ".join(f'"{c}" TEXT' for c in columns)
                        dst.execute(sqlalchemy.text(
                            f"CREATE TABLE IF NOT EXISTS {dest} ({col_defs})"
                        ))
                        is_first = False
                    col_list = ", ".join(f'"{c}"' for c in columns)
                    placeholders = ", ".join(f":{c}" for c in columns)
                    dst.execute(
                        sqlalchemy.text(f"INSERT INTO {dest} ({col_list}) VALUES ({placeholders})"),
                        records,
                    )
                row_count += len(records)
                offset += BATCH_SIZE
        return row_count

    # ------------------------------------------------------------------
    # MongoDB import
    # ------------------------------------------------------------------

    def _import_mongodb(self, source_config, target_engine, collection, target_table, if_exists) -> int:
        client = build_mongodb_client(source_config)
        row_count = 0
        is_first = True
        offset = 0

        try:
            db = client[source_config.database]
            while True:
                docs = list(db[collection].find({}, {"_id": 0}).skip(offset).limit(BATCH_SIZE))
                if not docs:
                    break
                chunk = self._normalize_mongodb(pd.DataFrame(docs))
                chunk.to_sql(
                    name=target_table,
                    con=target_engine,
                    schema=self.data,
                    if_exists="replace" if is_first else "append",
                    index=False,
                    method="multi",
                )
                row_count += len(chunk)
                is_first = False
                offset += BATCH_SIZE
        finally:
            client.close()
        return row_count

    # ------------------------------------------------------------------
    # Registry helpers
    # ------------------------------------------------------------------

    def _check_registry(self, conn, source_config, schema_name, source_table, tenant_id: str = "default") -> Optional[Dict]:
        try:
            result = conn.execute(
                text(
                    f"SELECT target_table, status, row_count, imported_at "
                    f"FROM {self.s}.table_registry "
                    f"WHERE source_engine=:e AND source_database=:db "
                    f"AND source_schema=:schema AND source_table=:t AND tenant_id=:tid"
                ),
                {
                    "e": source_config.engine_type,
                    "db": source_config.database,
                    "schema": schema_name or "",
                    "t": source_table,
                    "tid": tenant_id,
                },
            )
            row = result.fetchone()
        except Exception:
            return None
        if not row:
            return None
        return {
            "target_table": row[0],
            "status": row[1],
            "row_count": row[2],
            "imported_at": row[3].isoformat() if row[3] else None,
        }

    def _upsert_registry(self, conn, source_config, schema_name, source_table, target_table, row_count, tenant_id: str = "default") -> None:
        conn.execute(
            text(
                f"INSERT INTO {self.s}.table_registry "
                f"(source_engine, source_host, source_database, source_schema, source_table, target_table, tenant_id, status, row_count, imported_at) "
                f"VALUES (:e, :h, :db, :schema, :t, :tgt, :tid, 'IMPORTED', :rows, NOW()) "
                f"ON CONFLICT ON CONSTRAINT uq_table_registry_source DO UPDATE SET "
                f"  target_table=EXCLUDED.target_table, status='IMPORTED', "
                f"  row_count=EXCLUDED.row_count, imported_at=NOW()"
            ),
            {
                "e": source_config.engine_type,
                "h": source_config.host or "",
                "db": source_config.database,
                "schema": schema_name or "",
                "t": source_table,
                "tgt": target_table,
                "tid": tenant_id,
                "rows": row_count,
            },
        )

    # ------------------------------------------------------------------
    # Normalization
    # ------------------------------------------------------------------

    def _normalize(self, chunk: pd.DataFrame) -> pd.DataFrame:
        for col in chunk.columns:
            if chunk[col].dtype == object:
                chunk[col] = chunk[col].apply(self._safe)
        return chunk

    def _normalize_mongodb(self, chunk: pd.DataFrame) -> pd.DataFrame:
        for col in chunk.columns:
            chunk[col] = chunk[col].apply(self._safe_mongo)
        return chunk

    @staticmethod
    def _safe(v):
        if v is None or (isinstance(v, float) and pd.isna(v)):
            return None
        if isinstance(v, bytes):
            return v.hex()
        return v

    @staticmethod
    def _safe_mongo(v):
        if v is None:
            return None
        if isinstance(v, _JSON_TYPES):
            return json.dumps(v, default=str)
        if isinstance(v, (int, float, str, bool)):
            return v
        if isinstance(v, float) and pd.isna(v):
            return None
        return str(v)
