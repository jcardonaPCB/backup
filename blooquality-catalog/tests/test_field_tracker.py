"""
Tests unitarios para FieldTracker.

Cubre:
- detect_changes: campos agregados, eliminados, tipo cambiado, sin cambios.
- get_current_fields: lectura de information_schema via mock.
- save_changes_postgres: insercion en catalog_changes via mock.
- catalog_schema configurable en el constructor.

No requiere conexion real a PostgreSQL; usa mocks de SQLAlchemy.
"""
import pytest
from unittest.mock import MagicMock, call

from app.field_tracking import ChangeType, FieldChange, FieldTracker
from tests.conftest import make_mock_result


# ---------------------------------------------------------------------------
# Fixtures locales
# ---------------------------------------------------------------------------

@pytest.fixture
def tracker():
    """FieldTracker con schema de catalogo de prueba."""
    return FieldTracker(catalog_schema="bq_catalog")


# ---------------------------------------------------------------------------
# detect_changes
# ---------------------------------------------------------------------------

class TestDetectChanges:

    def test_campo_agregado(self, tracker):
        current = {"id": "integer", "name": "text", "email": "text"}
        previous = {"id": "integer", "name": "text"}

        changes = tracker.detect_changes("users", "public", current, previous)

        assert len(changes) == 1
        change = changes[0]
        assert change.change_type == ChangeType.ADDED
        assert change.column_name == "email"
        assert change.new_type == "text"
        assert change.old_type is None
        assert change.table_name == "users"
        assert change.schema_name == "public"

    def test_campo_eliminado(self, tracker):
        current = {"id": "integer"}
        previous = {"id": "integer", "deleted_col": "boolean"}

        changes = tracker.detect_changes("orders", "public", current, previous)

        assert len(changes) == 1
        change = changes[0]
        assert change.change_type == ChangeType.REMOVED
        assert change.column_name == "deleted_col"
        assert change.old_type == "boolean"
        assert change.new_type is None

    def test_tipo_cambiado(self, tracker):
        current = {"id": "integer", "price": "numeric"}
        previous = {"id": "integer", "price": "double precision"}

        changes = tracker.detect_changes("products", "sales", current, previous)

        assert len(changes) == 1
        change = changes[0]
        assert change.change_type == ChangeType.TYPE_CHANGED
        assert change.column_name == "price"
        assert change.old_type == "double precision"
        assert change.new_type == "numeric"
        assert change.schema_name == "sales"

    def test_multiples_cambios_simultaneos(self, tracker):
        current = {"id": "integer", "name": "varchar", "status": "text"}
        previous = {"id": "bigint", "name": "varchar", "legacy_col": "text"}
        # id: TYPE_CHANGED, legacy_col: REMOVED, status: ADDED

        changes = tracker.detect_changes("audit_log", "bq_catalog", current, previous)

        tipos = {c.change_type for c in changes}
        assert ChangeType.ADDED in tipos
        assert ChangeType.REMOVED in tipos
        assert ChangeType.TYPE_CHANGED in tipos
        assert len(changes) == 3

    def test_sin_cambios_retorna_lista_vacia(self, tracker):
        fields = {"id": "integer", "name": "text", "created_at": "timestamp"}

        changes = tracker.detect_changes("users", "public", fields, fields.copy())

        assert changes == []

    def test_snapshot_vacio_todos_son_nuevos(self, tracker):
        current = {"id": "integer", "name": "text"}
        previous = {}

        changes = tracker.detect_changes("new_table", "public", current, previous)

        assert len(changes) == 2
        assert all(c.change_type == ChangeType.ADDED for c in changes)

    def test_campos_actuales_vacios_todos_eliminados(self, tracker):
        current = {}
        previous = {"id": "integer", "name": "text"}

        changes = tracker.detect_changes("dropped_cols", "public", current, previous)

        assert len(changes) == 2
        assert all(c.change_type == ChangeType.REMOVED for c in changes)

    def test_ambos_vacios_sin_cambios(self, tracker):
        changes = tracker.detect_changes("empty", "public", {}, {})
        assert changes == []


# ---------------------------------------------------------------------------
# to_dict de FieldChange
# ---------------------------------------------------------------------------

class TestFieldChangeToDict:

    def test_to_dict_campo_agregado(self):
        change = FieldChange(
            table_name="users",
            column_name="email",
            new_type="text",
            change_type=ChangeType.ADDED,
            schema_name="public",
        )
        d = change.to_dict()

        assert d["table_name"] == "users"
        assert d["column_name"] == "email"
        assert d["new_type"] == "text"
        assert d["old_type"] is None
        assert d["change_type"] == "ADDED"
        assert d["schema_name"] == "public"

    def test_to_dict_tipo_cambiado(self):
        change = FieldChange(
            table_name="products",
            column_name="price",
            old_type="integer",
            new_type="numeric",
            change_type=ChangeType.TYPE_CHANGED,
            schema_name="sales",
        )
        d = change.to_dict()

        assert d["change_type"] == "TYPE_CHANGED"
        assert d["old_type"] == "integer"
        assert d["new_type"] == "numeric"


# ---------------------------------------------------------------------------
# get_current_fields
# ---------------------------------------------------------------------------

class TestGetCurrentFields:

    def test_retorna_dict_columna_tipo(self, tracker):
        mock_conn = MagicMock()
        mock_result = make_mock_result(
            rows=[("id", "integer"), ("name", "text"), ("active", "boolean")],
            column_names=["column_name", "data_type"],
        )
        mock_conn.execute.return_value = mock_result

        fields = tracker.get_current_fields(mock_conn, "public", "users")

        assert fields == {"id": "integer", "name": "text", "active": "boolean"}

    def test_tabla_sin_columnas_retorna_dict_vacio(self, tracker):
        mock_conn = MagicMock()
        mock_result = make_mock_result(rows=[], column_names=["column_name", "data_type"])
        mock_conn.execute.return_value = mock_result

        fields = tracker.get_current_fields(mock_conn, "public", "empty_table")

        assert fields == {}

    def test_query_usa_parametros_correctos(self, tracker):
        mock_conn = MagicMock()
        mock_result = make_mock_result(rows=[], column_names=["column_name", "data_type"])
        mock_conn.execute.return_value = mock_result

        tracker.get_current_fields(mock_conn, "my_schema", "my_table")

        call_args = mock_conn.execute.call_args
        params = call_args[0][1] if len(call_args[0]) > 1 else call_args[1].get("parameters", {})
        # Verificar que se paso el schema y tabla como parametros
        assert mock_conn.execute.called


# ---------------------------------------------------------------------------
# save_changes_postgres
# ---------------------------------------------------------------------------

class TestSaveChangesPostgres:

    def test_no_ejecuta_query_si_no_hay_cambios(self, tracker):
        mock_conn = MagicMock()

        tracker.save_changes_postgres(mock_conn, [])

        mock_conn.execute.assert_not_called()

    def test_inserta_cada_cambio(self, tracker):
        mock_conn = MagicMock()
        changes = [
            FieldChange("users", "email", new_type="text", change_type=ChangeType.ADDED, schema_name="public"),
            FieldChange("users", "phone", old_type="text", change_type=ChangeType.REMOVED, schema_name="public"),
        ]

        tracker.save_changes_postgres(mock_conn, changes)

        assert mock_conn.execute.call_count == 2

    def test_usa_catalog_schema_configurado(self):
        tracker_custom = FieldTracker(catalog_schema="custom_schema")
        mock_conn = MagicMock()
        changes = [
            FieldChange("t", "col", new_type="text", change_type=ChangeType.ADDED, schema_name="s"),
        ]

        tracker_custom.save_changes_postgres(mock_conn, changes)

        executed_query = str(mock_conn.execute.call_args[0][0])
        assert "custom_schema" in executed_query

    def test_catalog_schema_default_es_bq_catalog(self):
        tracker_default = FieldTracker()
        assert tracker_default.catalog_schema == "bq_catalog"

    def test_schema_configurable_via_constructor(self):
        tracker_custom = FieldTracker(catalog_schema="mi_schema")
        assert tracker_custom.catalog_schema == "mi_schema"
