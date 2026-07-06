"""Exploración de fuentes externas.

Operaciones:
  list_schemas — schemas/bases de datos disponibles en la fuente
  list_tables  — tablas de un schema
  preview      — primeras N filas (default LIMIT 100)
  full_scan    — tabla completa, explícito (usar con precaución en tablas grandes)
"""
from typing import Any, Dict, List

import pandas as pd
import sqlalchemy

from app.services.connector import build_external_engine, build_mongodb_client, get_source_table_ref
from app.utils.logger import get_logger

logger = get_logger(__name__)


class ExplorationService:

    # ------------------------------------------------------------------
    # list_schemas
    # ------------------------------------------------------------------

    def list_schemas(self, config) -> List[str]:
        if config.engine_type == "mongodb":
            client = build_mongodb_client(config)
            try:
                return sorted(client.list_database_names())
            finally:
                client.close()

        engine = build_external_engine(config)
        with engine.connect() as conn:
            if config.engine_type in ("mysql", "mariadb"):
                rows = conn.execute(sqlalchemy.text("SHOW DATABASES"))
                return [r[0] for r in rows]
            if config.engine_type == "mssql":
                rows = conn.execute(sqlalchemy.text(
                    "SELECT name FROM sys.databases WHERE state=0 ORDER BY name"
                ))
                return [r[0] for r in rows]
            if config.engine_type == "oracle":
                rows = conn.execute(sqlalchemy.text(
                    "SELECT username FROM all_users ORDER BY username"
                ))
                return [r[0] for r in rows]
            if config.engine_type == "sqlite":
                rows = conn.execute(sqlalchemy.text(
                    "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
                ))
                return [r[0] for r in rows]
            # postgresql
            rows = conn.execute(sqlalchemy.text(
                "SELECT schema_name FROM information_schema.schemata "
                "WHERE schema_name NOT IN ('pg_catalog','information_schema','pg_toast') "
                "ORDER BY schema_name"
            ))
            return [r[0] for r in rows]

    # ------------------------------------------------------------------
    # list_tables
    # ------------------------------------------------------------------

    def list_tables(self, config, schema_name: str) -> List[str]:
        if config.engine_type == "mongodb":
            client = build_mongodb_client(config)
            try:
                return sorted(client[config.database].list_collection_names())
            finally:
                client.close()

        engine = build_external_engine(config)
        with engine.connect() as conn:
            if config.engine_type == "sqlite":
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

    # ------------------------------------------------------------------
    # preview (LIMIT N — comportamiento por defecto)
    # ------------------------------------------------------------------

    def preview(self, config, schema_name: str, table_name: str, limit: int = 100) -> Dict[str, Any]:
        if config.engine_type == "mongodb":
            return self._mongo_read(config, table_name, limit)

        table_ref = get_source_table_ref(config.engine_type, schema_name, table_name)
        engine = build_external_engine(config)
        with engine.connect() as conn:
            result = conn.execute(sqlalchemy.text(f"SELECT * FROM {table_ref} LIMIT {int(limit)}"))
            columns = list(result.keys())
            rows = [dict(zip(columns, row)) for row in result.fetchall()]

        return {"columns": columns, "rows": rows, "row_count": len(rows)}

    # ------------------------------------------------------------------
    # full_scan (sin LIMIT — explícito)
    # ------------------------------------------------------------------

    def full_scan(self, config, schema_name: str, table_name: str) -> Dict[str, Any]:
        if config.engine_type == "mongodb":
            return self._mongo_read(config, table_name, limit=None)

        table_ref = get_source_table_ref(config.engine_type, schema_name, table_name)
        engine = build_external_engine(config)
        chunks = []
        with engine.connect() as conn:
            for chunk in pd.read_sql(f"SELECT * FROM {table_ref}", conn, chunksize=500):
                chunks.append(chunk)

        df = pd.concat(chunks, ignore_index=True) if chunks else pd.DataFrame()
        logger.info(f"full_scan completado: {table_name} — {len(df)} filas")
        return {
            "columns": list(df.columns),
            "rows": df.to_dict(orient="records"),
            "row_count": len(df),
        }

    # ------------------------------------------------------------------
    # MongoDB helper
    # ------------------------------------------------------------------

    def _mongo_read(self, config, collection: str, limit) -> Dict[str, Any]:
        client = build_mongodb_client(config)
        try:
            cursor = client[config.database][collection].find({}, {"_id": 0})
            docs = list(cursor.limit(limit) if limit else cursor)
            df = pd.DataFrame(docs) if docs else pd.DataFrame()
            return {
                "columns": list(df.columns),
                "rows": df.to_dict(orient="records"),
                "row_count": len(df),
            }
        finally:
            client.close()
