"""Modelos Pydantic por operation_type.

Todos los requests tienen la misma forma:
    { "operation_type": "<nombre>", "<param>": "..." }

Cada clase valida los parametros especificos de su operacion.
Los identificadores PostgreSQL (schema, table) se validan contra el patron seguro.
"""
from typing import Literal, Optional

from pydantic import BaseModel, field_validator

from app.dto.validators import pg_id as _pg_id
from app.dto.connection_models import ConnectionConfig


# ---------------------------------------------------------------------------
# Connection layer
# ---------------------------------------------------------------------------

class ConnectRequest(BaseModel):
    operation_type: Literal["connect"]
    source: ConnectionConfig


class DisconnectRequest(BaseModel):
    operation_type: Literal["disconnect"]
    connection_id: str


# ---------------------------------------------------------------------------
# Exploration layer
# ---------------------------------------------------------------------------

class ListSchemasRequest(BaseModel):
    operation_type: Literal["list_schemas"]
    connection_id: str


class ListTablesRequest(BaseModel):
    operation_type: Literal["list_tables"]
    connection_id: str
    schema_name: str

    @field_validator("schema_name")
    @classmethod
    def _val_schema(cls, v): return _pg_id(v, "schema_name")


class PreviewRequest(BaseModel):
    operation_type: Literal["preview"]
    connection_id: str
    schema_name: str
    table_name: str
    limit: int = 100

    @field_validator("schema_name", "table_name")
    @classmethod
    def _val_id(cls, v): return _pg_id(v, "schema_name/table_name")

    @field_validator("limit")
    @classmethod
    def _val_limit(cls, v):
        if v < 1 or v > 10_000:
            raise ValueError("limit debe estar entre 1 y 10000")
        return v


class FullScanRequest(BaseModel):
    operation_type: Literal["full_scan"]
    connection_id: str
    schema_name: str
    table_name: str

    @field_validator("schema_name", "table_name")
    @classmethod
    def _val_id(cls, v): return _pg_id(v, "schema_name/table_name")


# ---------------------------------------------------------------------------
# Metadata layer
# ---------------------------------------------------------------------------

class SnapshotRequest(BaseModel):
    operation_type: Literal["snapshot"]
    connection_id: str
    schema_name: str

    @field_validator("schema_name")
    @classmethod
    def _val_schema(cls, v): return _pg_id(v, "schema_name")


class FieldTrackingRequest(BaseModel):
    operation_type: Literal["field_tracking"]
    connection_id: str
    schema_name: str
    table_name: str

    @field_validator("schema_name", "table_name")
    @classmethod
    def _val_id(cls, v): return _pg_id(v, "schema_name/table_name")


class BlooAuditRequest(BaseModel):
    operation_type: Literal["bloo_audit"]
    connection_id: str
    schema_name: str = "public"

    @field_validator("schema_name")
    @classmethod
    def _val_schema(cls, v): return _pg_id(v, "schema_name")


# ---------------------------------------------------------------------------
# Ingestion layer
# ---------------------------------------------------------------------------

class ImportRequest(BaseModel):
    operation_type: Literal["import"]
    connection_id: str
    schema_name: str
    source_table: str
    target_table: str = ""
    if_exists: str = "skip"

    @field_validator("schema_name", "source_table")
    @classmethod
    def _val_id(cls, v): return _pg_id(v, "schema_name/source_table")

    @field_validator("target_table")
    @classmethod
    def _val_target(cls, v):
        return _pg_id(v, "target_table") if v else v

    @field_validator("if_exists")
    @classmethod
    def _val_policy(cls, v):
        v = v.strip().lower()
        if v not in ("skip", "overwrite"):
            raise ValueError("if_exists debe ser 'skip' o 'overwrite'")
        return v


class JobStatusRequest(BaseModel):
    operation_type: Literal["job_status"]
    job_id: str


class GetRegistryRequest(BaseModel):
    operation_type: Literal["get_registry"]


class UpdateStatusRequest(BaseModel):
    operation_type: Literal["update_status"]
    target_table: str
    status: str

    @field_validator("target_table")
    @classmethod
    def _val_table(cls, v): return _pg_id(v, "target_table")

    @field_validator("status")
    @classmethod
    def _val_status(cls, v):
        s = v.strip().upper()
        if s not in ("IMPORTED", "VIEWED"):
            raise ValueError("status debe ser 'IMPORTED' o 'VIEWED'")
        return s
