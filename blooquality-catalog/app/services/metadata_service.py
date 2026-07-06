"""Metadata: snapshots versionados, field_tracking y bloo_audit.

Lee estructura de la fuente externa y persiste en la BD interna (bq_catalog).
Cada snapshot tiene un numero de version incremental por schema/tabla.
Cada run de field_tracking se identifica con un tracking_run_id unico.
"""
import uuid
from typing import Any, Dict, List

import sqlalchemy
from sqlalchemy import text

from app.field_tracking import FieldTracker
from app.services.connector import build_external_engine, build_mongodb_client
from app.utils.logger import get_logger

logger = get_logger(__name__)

_SNAPSHOT_DDL = """
CREATE TABLE IF NOT EXISTS {schema}.field_snapshots (
    id               SERIAL    PRIMARY KEY,
    table_name       TEXT      NOT NULL,
    column_name      TEXT      NOT NULL,
    data_type        TEXT,
    snapshot_date    TIMESTAMP DEFAULT NOW(),
    schema_name      TEXT      NOT NULL,
    snapshot_version INT       NOT NULL DEFAULT 1,
    tenant_id        TEXT      NOT NULL DEFAULT 'default'
)
"""

_CHANGES_DDL = """
CREATE TABLE IF NOT EXISTS {schema}.catalog_changes (
    id              SERIAL    PRIMARY KEY,
    table_name      TEXT      NOT NULL,
    column_name     TEXT      NOT NULL,
    old_type        TEXT,
    new_type        TEXT,
    change_type     TEXT,
    detected_at     TIMESTAMP DEFAULT NOW(),
    schema_name     TEXT,
    tracking_run_id UUID,
    tenant_id       TEXT      NOT NULL DEFAULT 'default'
)
"""


class MetadataService:

    def __init__(self, catalog_schema: str = "bq_catalog") -> None:
        self.s = catalog_schema
        self._tracker = FieldTracker(catalog_schema=catalog_schema)

    # ------------------------------------------------------------------
    # snapshot
    # ------------------------------------------------------------------

    def snapshot(
        self,
        source_config,
        internal_engine: sqlalchemy.engine.Engine,
        schema_name: str,
        tenant_id: str = "default",
    ) -> Dict[str, Any]:
        """Reads column structure from external source, saves a versioned snapshot internally."""
        if source_config.engine_type == "mongodb":
            raise ValueError("snapshot no soportado para MongoDB")

        ext_engine = build_external_engine(source_config)

        with ext_engine.connect() as ext_conn:
            tables = self._get_tables(ext_conn, source_config.engine_type, schema_name)
            all_fields = {}
            for table in tables:
                try:
                    all_fields[table] = self._tracker.get_current_fields(ext_conn, schema_name, table)
                except Exception as exc:
                    logger.warning(f"No se pudo leer {schema_name}.{table}: {exc}")

        total_fields = 0
        with internal_engine.begin() as int_conn:
            int_conn.execute(text(_SNAPSHOT_DDL.format(schema=self.s)))
            version = self._next_schema_version(int_conn, schema_name, tenant_id)

            for table, fields in all_fields.items():
                for col, dtype in fields.items():
                    int_conn.execute(
                        text(
                            f"INSERT INTO {self.s}.field_snapshots "
                            f"(table_name, column_name, data_type, snapshot_date, schema_name, snapshot_version, tenant_id) "
                            f"VALUES (:t, :c, :d, NOW(), :s, :v, :tid)"
                        ),
                        {"t": table, "c": col, "d": dtype, "s": schema_name, "v": version, "tid": tenant_id},
                    )
                    total_fields += 1

        logger.info(f"Snapshot v{version} guardado: {schema_name} — {len(all_fields)} tablas, {total_fields} campos")
        return {
            "schema_name": schema_name,
            "snapshot_version": version,
            "tables_processed": len(all_fields),
            "total_fields_saved": total_fields,
        }

    # ------------------------------------------------------------------
    # field_tracking
    # ------------------------------------------------------------------

    def field_tracking(
        self,
        source_config,
        internal_engine: sqlalchemy.engine.Engine,
        schema_name: str,
        table_name: str,
        tenant_id: str = "default",
    ) -> Dict[str, Any]:
        """Compares current external fields against latest snapshot, records changes."""
        if source_config.engine_type == "mongodb":
            raise ValueError("field_tracking no soportado para MongoDB")

        run_id = str(uuid.uuid4())
        ext_engine = build_external_engine(source_config)

        with ext_engine.connect() as ext_conn:
            current_fields = self._tracker.get_current_fields(ext_conn, schema_name, table_name)

        with internal_engine.begin() as int_conn:
            int_conn.execute(text(_CHANGES_DDL.format(schema=self.s)))

            # Latest snapshot for this table and tenant
            result = int_conn.execute(
                text(
                    f"SELECT column_name, data_type FROM {self.s}.field_snapshots "
                    f"WHERE schema_name=:s AND table_name=:t AND tenant_id=:tid "
                    f"AND snapshot_version=("
                    f"  SELECT MAX(snapshot_version) FROM {self.s}.field_snapshots "
                    f"  WHERE schema_name=:s AND table_name=:t AND tenant_id=:tid"
                    f")"
                ),
                {"s": schema_name, "t": table_name, "tid": tenant_id},
            )
            previous_fields = {row[0]: row[1] for row in result}

            changes = self._tracker.detect_changes(table_name, schema_name, current_fields, previous_fields)

            for change in changes:
                d = change.to_dict()
                int_conn.execute(
                    text(
                        f"INSERT INTO {self.s}.catalog_changes "
                        f"(table_name, column_name, old_type, new_type, change_type, detected_at, schema_name, tracking_run_id, tenant_id) "
                        f"VALUES (:table_name, :column_name, :old_type, :new_type, :change_type, NOW(), :schema_name, :run_id, :tid)"
                    ),
                    {**d, "run_id": run_id, "tid": tenant_id},
                )

            # Save new snapshot version for this table and tenant
            if current_fields:
                new_ver = self._next_table_version(int_conn, schema_name, table_name, tenant_id)
                int_conn.execute(text(_SNAPSHOT_DDL.format(schema=self.s)))
                for col, dtype in current_fields.items():
                    int_conn.execute(
                        text(
                            f"INSERT INTO {self.s}.field_snapshots "
                            f"(table_name, column_name, data_type, snapshot_date, schema_name, snapshot_version, tenant_id) "
                            f"VALUES (:t, :c, :d, NOW(), :s, :v, :tid)"
                        ),
                        {"t": table_name, "c": col, "d": dtype, "s": schema_name, "v": new_ver, "tid": tenant_id},
                    )

        return {
            "schema_name": schema_name,
            "table_name": table_name,
            "tracking_run_id": run_id,
            "changes_detected": len(changes),
            "changes": [c.to_dict() for c in changes],
        }

    # ------------------------------------------------------------------
    # bloo_audit
    # ------------------------------------------------------------------

    def bloo_audit(self, source_config, schema_name: str) -> Dict[str, Any]:
        """Catalogs external schema structure. Read-only, no internal writes."""
        if source_config.engine_type == "mongodb":
            client = build_mongodb_client(source_config)
            try:
                collections = client[source_config.database].list_collection_names()
                return {
                    "schema_name": source_config.database,
                    "tables_cataloged": len(collections),
                    "fields_cataloged": 0,
                }
            finally:
                client.close()

        ext_engine = build_external_engine(source_config)
        with ext_engine.connect() as conn:
            tables = self._get_tables(conn, source_config.engine_type, schema_name)
            total_fields = 0
            for table in tables:
                try:
                    fields = self._tracker.get_current_fields(conn, schema_name, table)
                    total_fields += len(fields)
                except Exception:
                    pass

        return {
            "schema_name": schema_name,
            "tables_cataloged": len(tables),
            "fields_cataloged": total_fields,
        }

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _get_tables(self, conn, engine_type: str, schema_name: str) -> List[str]:
        if engine_type == "sqlite":
            rows = conn.execute(sqlalchemy.text(
                "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
            ))
        else:
            rows = conn.execute(
                sqlalchemy.text(
                    "SELECT table_name FROM information_schema.tables "
                    "WHERE table_schema=:schema ORDER BY table_name"
                ),
                {"schema": schema_name},
            )
        return [r[0] for r in rows]

    def _next_schema_version(self, conn, schema_name: str, tenant_id: str = "default") -> int:
        result = conn.execute(
            text(
                f"SELECT COALESCE(MAX(snapshot_version), 0) + 1 "
                f"FROM {self.s}.field_snapshots WHERE schema_name=:s AND tenant_id=:tid"
            ),
            {"s": schema_name, "tid": tenant_id},
        )
        return result.scalar()

    def _next_table_version(self, conn, schema_name: str, table_name: str, tenant_id: str = "default") -> int:
        result = conn.execute(
            text(
                f"SELECT COALESCE(MAX(snapshot_version), 0) + 1 "
                f"FROM {self.s}.field_snapshots WHERE schema_name=:s AND table_name=:t AND tenant_id=:tid"
            ),
            {"s": schema_name, "t": table_name, "tid": tenant_id},
        )
        return result.scalar()
