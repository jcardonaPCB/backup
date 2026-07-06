"""Tests de validacion de modelos Pydantic para operation_type.

Cubre:
- Todos los 13 modelos de request con sus campos obligatorios
- Identificadores PostgreSQL validos e invalidos (SQL injection, espacios, guiones)
- Limites de longitud (max 63 chars)
- Validadores especificos: limit (1-10000), if_exists (skip|overwrite), status (IMPORTED|VIEWED)
- Campos requeridos vs opcionales con defaults
"""
import pytest
from pydantic import ValidationError

from app.dto.request_models import (
    BlooAuditRequest,
    ConnectRequest,
    DisconnectRequest,
    FieldTrackingRequest,
    FullScanRequest,
    GetRegistryRequest,
    ImportRequest,
    JobStatusRequest,
    ListSchemasRequest,
    ListTablesRequest,
    PreviewRequest,
    SnapshotRequest,
    UpdateStatusRequest,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

VALID_SOURCE = {
    "engine_type": "postgresql",
    "host": "localhost",
    "database": "mydb",
    "username": "user",
    "password": "pass",
}

CONN_ID = "abc123-xyz"


# ---------------------------------------------------------------------------
# ConnectRequest
# ---------------------------------------------------------------------------

class TestConnectRequest:

    def test_valido(self):
        req = ConnectRequest(operation_type="connect", source=VALID_SOURCE)
        assert req.operation_type == "connect"
        assert req.source.engine_type == "postgresql"

    def test_source_requerido(self):
        with pytest.raises(ValidationError):
            ConnectRequest(operation_type="connect")  # type: ignore

    def test_operation_type_invalido(self):
        with pytest.raises(ValidationError):
            ConnectRequest(operation_type="wrong", source=VALID_SOURCE)

    def test_source_engine_invalido(self):
        with pytest.raises(ValidationError):
            ConnectRequest(operation_type="connect", source={**VALID_SOURCE, "engine_type": "sqlite3"})


# ---------------------------------------------------------------------------
# DisconnectRequest
# ---------------------------------------------------------------------------

class TestDisconnectRequest:

    def test_valido(self):
        req = DisconnectRequest(operation_type="disconnect", connection_id=CONN_ID)
        assert req.connection_id == CONN_ID

    def test_connection_id_requerido(self):
        with pytest.raises(ValidationError):
            DisconnectRequest(operation_type="disconnect")  # type: ignore


# ---------------------------------------------------------------------------
# ListSchemasRequest
# ---------------------------------------------------------------------------

class TestListSchemasRequest:

    def test_valido(self):
        req = ListSchemasRequest(operation_type="list_schemas", connection_id=CONN_ID)
        assert req.operation_type == "list_schemas"

    def test_connection_id_requerido(self):
        with pytest.raises(ValidationError):
            ListSchemasRequest(operation_type="list_schemas")  # type: ignore


# ---------------------------------------------------------------------------
# ListTablesRequest
# ---------------------------------------------------------------------------

class TestListTablesRequest:

    def test_valido(self):
        req = ListTablesRequest(operation_type="list_tables", connection_id=CONN_ID, schema_name="public")
        assert req.schema_name == "public"

    def test_schema_invalido_con_punto(self):
        with pytest.raises(ValidationError):
            ListTablesRequest(operation_type="list_tables", connection_id=CONN_ID, schema_name="db.public")

    def test_schema_invalido_con_espacios(self):
        with pytest.raises(ValidationError):
            ListTablesRequest(operation_type="list_tables", connection_id=CONN_ID, schema_name="my schema")

    def test_schema_invalido_sql_injection(self):
        with pytest.raises(ValidationError):
            ListTablesRequest(
                operation_type="list_tables",
                connection_id=CONN_ID,
                schema_name="public'; DROP TABLE users; --",
            )

    def test_schema_invalido_inicia_con_numero(self):
        with pytest.raises(ValidationError):
            ListTablesRequest(operation_type="list_tables", connection_id=CONN_ID, schema_name="1schema")

    def test_schema_invalido_vacio(self):
        with pytest.raises(ValidationError):
            ListTablesRequest(operation_type="list_tables", connection_id=CONN_ID, schema_name="")

    def test_schema_invalido_excede_63_chars(self):
        with pytest.raises(ValidationError):
            ListTablesRequest(
                operation_type="list_tables",
                connection_id=CONN_ID,
                schema_name="a" * 64,
            )

    def test_schema_valido_longitud_exacta_63(self):
        req = ListTablesRequest(
            operation_type="list_tables",
            connection_id=CONN_ID,
            schema_name="a" * 63,
        )
        assert len(req.schema_name) == 63

    def test_schema_valido_inicia_con_guion_bajo(self):
        req = ListTablesRequest(operation_type="list_tables", connection_id=CONN_ID, schema_name="_private")
        assert req.schema_name == "_private"


# ---------------------------------------------------------------------------
# PreviewRequest
# ---------------------------------------------------------------------------

class TestPreviewRequest:

    def test_valido_con_defaults(self):
        req = PreviewRequest(
            operation_type="preview",
            connection_id=CONN_ID,
            schema_name="public",
            table_name="users",
        )
        assert req.limit == 100

    def test_limit_personalizado(self):
        req = PreviewRequest(
            operation_type="preview",
            connection_id=CONN_ID,
            schema_name="public",
            table_name="users",
            limit=500,
        )
        assert req.limit == 500

    def test_limit_minimo_1(self):
        req = PreviewRequest(
            operation_type="preview", connection_id=CONN_ID,
            schema_name="s", table_name="t", limit=1,
        )
        assert req.limit == 1

    def test_limit_maximo_10000(self):
        req = PreviewRequest(
            operation_type="preview", connection_id=CONN_ID,
            schema_name="s", table_name="t", limit=10000,
        )
        assert req.limit == 10000

    def test_limit_cero_invalido(self):
        with pytest.raises(ValidationError):
            PreviewRequest(
                operation_type="preview", connection_id=CONN_ID,
                schema_name="s", table_name="t", limit=0,
            )

    def test_limit_negativo_invalido(self):
        with pytest.raises(ValidationError):
            PreviewRequest(
                operation_type="preview", connection_id=CONN_ID,
                schema_name="s", table_name="t", limit=-10,
            )

    def test_limit_mayor_10000_invalido(self):
        with pytest.raises(ValidationError):
            PreviewRequest(
                operation_type="preview", connection_id=CONN_ID,
                schema_name="s", table_name="t", limit=10001,
            )

    def test_table_name_invalido_con_guion(self):
        with pytest.raises(ValidationError):
            PreviewRequest(
                operation_type="preview", connection_id=CONN_ID,
                schema_name="public", table_name="my-table",
            )

    def test_table_name_invalido_con_asterisco(self):
        with pytest.raises(ValidationError):
            PreviewRequest(
                operation_type="preview", connection_id=CONN_ID,
                schema_name="public", table_name="users*",
            )


# ---------------------------------------------------------------------------
# FullScanRequest
# ---------------------------------------------------------------------------

class TestFullScanRequest:

    def test_valido(self):
        req = FullScanRequest(
            operation_type="full_scan",
            connection_id=CONN_ID,
            schema_name="public",
            table_name="events",
        )
        assert req.table_name == "events"

    def test_table_invalido_con_punto(self):
        with pytest.raises(ValidationError):
            FullScanRequest(
                operation_type="full_scan",
                connection_id=CONN_ID,
                schema_name="public",
                table_name="schema.table",
            )


# ---------------------------------------------------------------------------
# SnapshotRequest
# ---------------------------------------------------------------------------

class TestSnapshotRequest:

    def test_valido(self):
        req = SnapshotRequest(operation_type="snapshot", connection_id=CONN_ID, schema_name="sales")
        assert req.schema_name == "sales"

    def test_schema_invalido(self):
        with pytest.raises(ValidationError):
            SnapshotRequest(operation_type="snapshot", connection_id=CONN_ID, schema_name="bad-schema")


# ---------------------------------------------------------------------------
# FieldTrackingRequest
# ---------------------------------------------------------------------------

class TestFieldTrackingRequest:

    def test_valido(self):
        req = FieldTrackingRequest(
            operation_type="field_tracking",
            connection_id=CONN_ID,
            schema_name="public",
            table_name="users",
        )
        assert req.schema_name == "public"
        assert req.table_name == "users"

    def test_valido_con_guion_bajo(self):
        req = FieldTrackingRequest(
            operation_type="field_tracking",
            connection_id=CONN_ID,
            schema_name="my_schema",
            table_name="my_table_v2",
        )
        assert req.table_name == "my_table_v2"

    def test_schema_invalido_con_comilla_simple(self):
        with pytest.raises(ValidationError):
            FieldTrackingRequest(
                operation_type="field_tracking",
                connection_id=CONN_ID,
                schema_name="public'; DROP TABLE users; --",
                table_name="t",
            )

    def test_schema_invalido_con_guion(self):
        with pytest.raises(ValidationError):
            FieldTrackingRequest(
                operation_type="field_tracking",
                connection_id=CONN_ID,
                schema_name="my-schema",
                table_name="users",
            )

    def test_schema_vacio_invalido(self):
        with pytest.raises(ValidationError):
            FieldTrackingRequest(
                operation_type="field_tracking",
                connection_id=CONN_ID,
                schema_name="",
                table_name="users",
            )

    def test_table_name_vacio_invalido(self):
        with pytest.raises(ValidationError):
            FieldTrackingRequest(
                operation_type="field_tracking",
                connection_id=CONN_ID,
                schema_name="public",
                table_name="",
            )

    def test_schema_excede_63_chars(self):
        with pytest.raises(ValidationError):
            FieldTrackingRequest(
                operation_type="field_tracking",
                connection_id=CONN_ID,
                schema_name="a" * 64,
                table_name="users",
            )

    def test_schema_longitud_exacta_63(self):
        req = FieldTrackingRequest(
            operation_type="field_tracking",
            connection_id=CONN_ID,
            schema_name="a" * 63,
            table_name="users",
        )
        assert len(req.schema_name) == 63

    def test_schema_requerido(self):
        with pytest.raises(ValidationError):
            FieldTrackingRequest(operation_type="field_tracking", connection_id=CONN_ID, table_name="users")  # type: ignore

    def test_table_name_requerido(self):
        with pytest.raises(ValidationError):
            FieldTrackingRequest(operation_type="field_tracking", connection_id=CONN_ID, schema_name="public")  # type: ignore


# ---------------------------------------------------------------------------
# BlooAuditRequest
# ---------------------------------------------------------------------------

class TestBlooAuditRequest:

    def test_default_schema_public(self):
        req = BlooAuditRequest(operation_type="bloo_audit", connection_id=CONN_ID)
        assert req.schema_name == "public"

    def test_schema_personalizado(self):
        req = BlooAuditRequest(operation_type="bloo_audit", connection_id=CONN_ID, schema_name="sales")
        assert req.schema_name == "sales"

    def test_schema_invalido(self):
        with pytest.raises(ValidationError):
            BlooAuditRequest(operation_type="bloo_audit", connection_id=CONN_ID, schema_name="bad-name")


# ---------------------------------------------------------------------------
# ImportRequest
# ---------------------------------------------------------------------------

class TestImportRequest:

    def test_valido_con_defaults(self):
        req = ImportRequest(
            operation_type="import",
            connection_id=CONN_ID,
            schema_name="public",
            source_table="orders",
        )
        assert req.if_exists == "skip"
        assert req.target_table == ""

    def test_if_exists_overwrite(self):
        req = ImportRequest(
            operation_type="import",
            connection_id=CONN_ID,
            schema_name="public",
            source_table="orders",
            if_exists="overwrite",
        )
        assert req.if_exists == "overwrite"

    def test_if_exists_invalido(self):
        with pytest.raises(ValidationError):
            ImportRequest(
                operation_type="import",
                connection_id=CONN_ID,
                schema_name="public",
                source_table="orders",
                if_exists="replace",
            )

    def test_if_exists_invalido_fail(self):
        with pytest.raises(ValidationError):
            ImportRequest(
                operation_type="import",
                connection_id=CONN_ID,
                schema_name="public",
                source_table="orders",
                if_exists="fail",
            )

    def test_target_table_valido(self):
        req = ImportRequest(
            operation_type="import",
            connection_id=CONN_ID,
            schema_name="public",
            source_table="orders",
            target_table="orders_copy",
        )
        assert req.target_table == "orders_copy"

    def test_source_table_invalido(self):
        with pytest.raises(ValidationError):
            ImportRequest(
                operation_type="import",
                connection_id=CONN_ID,
                schema_name="public",
                source_table="my-table",
            )

    def test_schema_invalido(self):
        with pytest.raises(ValidationError):
            ImportRequest(
                operation_type="import",
                connection_id=CONN_ID,
                schema_name="bad schema",
                source_table="orders",
            )


# ---------------------------------------------------------------------------
# JobStatusRequest
# ---------------------------------------------------------------------------

class TestJobStatusRequest:

    def test_valido(self):
        req = JobStatusRequest(operation_type="job_status", job_id="uuid-xyz-123")
        assert req.job_id == "uuid-xyz-123"

    def test_job_id_requerido(self):
        with pytest.raises(ValidationError):
            JobStatusRequest(operation_type="job_status")  # type: ignore


# ---------------------------------------------------------------------------
# GetRegistryRequest
# ---------------------------------------------------------------------------

class TestGetRegistryRequest:

    def test_valido(self):
        req = GetRegistryRequest(operation_type="get_registry")
        assert req.operation_type == "get_registry"

    def test_operation_type_invalido(self):
        with pytest.raises(ValidationError):
            GetRegistryRequest(operation_type="import")


# ---------------------------------------------------------------------------
# UpdateStatusRequest
# ---------------------------------------------------------------------------

class TestUpdateStatusRequest:

    def test_valido_imported(self):
        req = UpdateStatusRequest(
            operation_type="update_status",
            target_table="orders_copy",
            status="IMPORTED",
        )
        assert req.status == "IMPORTED"

    def test_valido_viewed(self):
        req = UpdateStatusRequest(
            operation_type="update_status",
            target_table="orders_copy",
            status="VIEWED",
        )
        assert req.status == "VIEWED"

    def test_status_case_insensitive(self):
        req = UpdateStatusRequest(
            operation_type="update_status",
            target_table="orders_copy",
            status="imported",
        )
        assert req.status == "IMPORTED"

    def test_status_invalido(self):
        with pytest.raises(ValidationError):
            UpdateStatusRequest(
                operation_type="update_status",
                target_table="orders_copy",
                status="DELETED",
            )

    def test_status_invalido_pending(self):
        with pytest.raises(ValidationError):
            UpdateStatusRequest(
                operation_type="update_status",
                target_table="orders_copy",
                status="pending",
            )

    def test_target_table_invalido(self):
        with pytest.raises(ValidationError):
            UpdateStatusRequest(
                operation_type="update_status",
                target_table="my-table",
                status="IMPORTED",
            )

    def test_target_table_invalido_sql_injection(self):
        with pytest.raises(ValidationError):
            UpdateStatusRequest(
                operation_type="update_status",
                target_table="orders; DROP TABLE users",
                status="IMPORTED",
            )
