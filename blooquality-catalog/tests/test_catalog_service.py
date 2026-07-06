"""Tests unitarios para ExplorationService.

Cubre:
- list_schemas: schemas por tipo de engine (postgresql, mysql, mongodb)
- list_tables: tablas de un schema
- preview: primeras N filas con LIMIT aplicado
- full_scan: tabla completa via pandas chunks

No requiere fuentes externas — mockea build_external_engine, build_mongodb_client y pd.read_sql.
"""
import pytest
import pandas as pd
from unittest.mock import MagicMock, patch

from app.services.exploration_service import ExplorationService
from app.dto.connection_models import ConnectionConfig


def make_config(engine_type="postgresql", **kwargs):
    defaults = {
        "engine_type": engine_type,
        "host": "localhost",
        "database": "mydb",
        "username": "user",
        "password": "pass",
    }
    if engine_type == "mongodb":
        defaults.pop("username", None)
        defaults.pop("password", None)
    defaults.update(kwargs)
    return ConnectionConfig(**defaults)


def make_engine_mock(rows):
    """Returns a mock engine whose connect().__enter__ yields an iterable of rows."""
    mock_conn = MagicMock()
    mock_conn.__enter__ = MagicMock(return_value=mock_conn)
    mock_conn.__exit__ = MagicMock(return_value=False)

    mock_result = MagicMock()
    mock_result.__iter__ = MagicMock(return_value=iter(rows))
    mock_conn.execute.return_value = mock_result

    mock_engine = MagicMock()
    mock_engine.connect.return_value = mock_conn
    return mock_engine, mock_conn


@pytest.fixture
def svc():
    return ExplorationService()


# ---------------------------------------------------------------------------
# list_schemas
# ---------------------------------------------------------------------------

class TestListSchemas:

    def test_postgresql_retorna_schemas(self, svc):
        rows = [("public",), ("sales",), ("hr",)]
        mock_engine, _ = make_engine_mock(rows)
        config = make_config()
        with patch("app.services.exploration_service.build_external_engine", return_value=mock_engine):
            result = svc.list_schemas(config)
        assert result == ["public", "sales", "hr"]

    def test_postgresql_sin_schemas_retorna_lista_vacia(self, svc):
        mock_engine, _ = make_engine_mock([])
        config = make_config()
        with patch("app.services.exploration_service.build_external_engine", return_value=mock_engine):
            result = svc.list_schemas(config)
        assert result == []

    def test_mysql_ejecuta_show_databases(self, svc):
        rows = [("information_schema",), ("mydb",)]
        mock_engine, mock_conn = make_engine_mock(rows)
        config = make_config(engine_type="mysql", port=3306)
        with patch("app.services.exploration_service.build_external_engine", return_value=mock_engine):
            result = svc.list_schemas(config)
        sql = str(mock_conn.execute.call_args[0][0])
        assert "SHOW DATABASES" in sql.upper()
        assert result == ["information_schema", "mydb"]

    def test_mongodb_usa_list_database_names(self, svc):
        mock_client = MagicMock()
        mock_client.list_database_names.return_value = ["admin", "mydb", "test"]
        config = make_config(engine_type="mongodb")
        with patch("app.services.exploration_service.build_mongodb_client", return_value=mock_client):
            result = svc.list_schemas(config)
        assert result == sorted(["admin", "mydb", "test"])
        mock_client.close.assert_called_once()

    def test_mssql_usa_sys_databases(self, svc):
        rows = [("master",), ("mydb",)]
        mock_engine, mock_conn = make_engine_mock(rows)
        config = make_config(engine_type="mssql", port=1433)
        with patch("app.services.exploration_service.build_external_engine", return_value=mock_engine):
            svc.list_schemas(config)
        sql = str(mock_conn.execute.call_args[0][0])
        assert "sys.databases" in sql.lower()


# ---------------------------------------------------------------------------
# list_tables
# ---------------------------------------------------------------------------

class TestListTables:

    def test_postgresql_lista_tablas(self, svc):
        rows = [("orders",), ("users",)]
        mock_engine, _ = make_engine_mock(rows)
        config = make_config()
        with patch("app.services.exploration_service.build_external_engine", return_value=mock_engine):
            result = svc.list_tables(config, "public")
        assert result == ["orders", "users"]

    def test_pasa_schema_como_parametro(self, svc):
        mock_engine, mock_conn = make_engine_mock([])
        config = make_config()
        with patch("app.services.exploration_service.build_external_engine", return_value=mock_engine):
            svc.list_tables(config, "my_schema")
        params = mock_conn.execute.call_args[0][1]
        assert params["schema"] == "my_schema"

    def test_schema_sin_tablas_retorna_lista_vacia(self, svc):
        mock_engine, _ = make_engine_mock([])
        config = make_config()
        with patch("app.services.exploration_service.build_external_engine", return_value=mock_engine):
            result = svc.list_tables(config, "empty_schema")
        assert result == []

    def test_mongodb_lista_colecciones(self, svc):
        mock_client = MagicMock()
        mock_db = MagicMock()
        mock_db.list_collection_names.return_value = ["colA", "colB"]
        mock_client.__getitem__ = MagicMock(return_value=mock_db)
        config = make_config(engine_type="mongodb")
        with patch("app.services.exploration_service.build_mongodb_client", return_value=mock_client):
            result = svc.list_tables(config, "")
        assert sorted(result) == ["colA", "colB"]
        mock_client.close.assert_called_once()

    def test_una_sola_tabla(self, svc):
        mock_engine, _ = make_engine_mock([("solo_table",)])
        config = make_config()
        with patch("app.services.exploration_service.build_external_engine", return_value=mock_engine):
            result = svc.list_tables(config, "public")
        assert result == ["solo_table"]


# ---------------------------------------------------------------------------
# preview
# ---------------------------------------------------------------------------

class TestPreview:

    def _make_preview_engine(self, columns, rows_data):
        mock_conn = MagicMock()
        mock_conn.__enter__ = MagicMock(return_value=mock_conn)
        mock_conn.__exit__ = MagicMock(return_value=False)

        mock_result = MagicMock()
        mock_result.keys.return_value = columns
        mock_result.fetchall.return_value = [tuple(r) for r in rows_data]
        mock_conn.execute.return_value = mock_result

        mock_engine = MagicMock()
        mock_engine.connect.return_value = mock_conn
        return mock_engine, mock_conn

    def test_retorna_columnas_y_filas(self, svc):
        config = make_config()
        mock_engine, _ = self._make_preview_engine(
            ["id", "name"],
            [[1, "Alice"], [2, "Bob"]],
        )
        with patch("app.services.exploration_service.build_external_engine", return_value=mock_engine), \
             patch("app.services.exploration_service.get_source_table_ref", return_value="public.users"):
            result = svc.preview(config, "public", "users", limit=100)

        assert result["columns"] == ["id", "name"]
        assert len(result["rows"]) == 2
        assert result["row_count"] == 2
        assert result["rows"][0] == {"id": 1, "name": "Alice"}

    def test_limit_se_incluye_en_la_query(self, svc):
        config = make_config()
        mock_engine, mock_conn = self._make_preview_engine(["id"], [])
        with patch("app.services.exploration_service.build_external_engine", return_value=mock_engine), \
             patch("app.services.exploration_service.get_source_table_ref", return_value="s.t"):
            svc.preview(config, "s", "t", limit=42)
        sql = str(mock_conn.execute.call_args[0][0])
        assert "42" in sql

    def test_limit_default_es_100(self, svc):
        config = make_config()
        mock_engine, mock_conn = self._make_preview_engine(["id"], [])
        with patch("app.services.exploration_service.build_external_engine", return_value=mock_engine), \
             patch("app.services.exploration_service.get_source_table_ref", return_value="s.t"):
            svc.preview(config, "s", "t")
        sql = str(mock_conn.execute.call_args[0][0])
        assert "100" in sql

    def test_tabla_vacia_retorna_row_count_cero(self, svc):
        config = make_config()
        mock_engine, _ = self._make_preview_engine(["col1", "col2"], [])
        with patch("app.services.exploration_service.build_external_engine", return_value=mock_engine), \
             patch("app.services.exploration_service.get_source_table_ref", return_value="s.t"):
            result = svc.preview(config, "s", "t")
        assert result["row_count"] == 0
        assert result["rows"] == []

    def test_estructura_respuesta(self, svc):
        config = make_config()
        mock_engine, _ = self._make_preview_engine(["x"], [[1]])
        with patch("app.services.exploration_service.build_external_engine", return_value=mock_engine), \
             patch("app.services.exploration_service.get_source_table_ref", return_value="s.t"):
            result = svc.preview(config, "s", "t")
        assert "columns" in result
        assert "rows" in result
        assert "row_count" in result


# ---------------------------------------------------------------------------
# full_scan
# ---------------------------------------------------------------------------

class TestFullScan:

    def test_retorna_todos_los_datos(self, svc):
        config = make_config()
        df = pd.DataFrame({"id": [1, 2, 3], "name": ["a", "b", "c"]})
        mock_engine = MagicMock()
        mock_conn = MagicMock()
        mock_conn.__enter__ = MagicMock(return_value=mock_conn)
        mock_conn.__exit__ = MagicMock(return_value=False)
        mock_engine.connect.return_value = mock_conn

        with patch("app.services.exploration_service.build_external_engine", return_value=mock_engine), \
             patch("app.services.exploration_service.get_source_table_ref", return_value="s.t"), \
             patch("app.services.exploration_service.pd.read_sql", return_value=iter([df])):
            result = svc.full_scan(config, "s", "t")

        assert result["row_count"] == 3
        assert result["columns"] == ["id", "name"]
        assert len(result["rows"]) == 3

    def test_tabla_vacia_sin_chunks(self, svc):
        config = make_config()
        mock_engine = MagicMock()
        mock_conn = MagicMock()
        mock_conn.__enter__ = MagicMock(return_value=mock_conn)
        mock_conn.__exit__ = MagicMock(return_value=False)
        mock_engine.connect.return_value = mock_conn

        with patch("app.services.exploration_service.build_external_engine", return_value=mock_engine), \
             patch("app.services.exploration_service.get_source_table_ref", return_value="s.t"), \
             patch("app.services.exploration_service.pd.read_sql", return_value=iter([])):
            result = svc.full_scan(config, "s", "t")

        assert result["row_count"] == 0
        assert result["rows"] == []
        assert result["columns"] == []

    def test_multiples_chunks_se_concatenan(self, svc):
        config = make_config()
        chunk1 = pd.DataFrame({"id": [1, 2], "val": ["a", "b"]})
        chunk2 = pd.DataFrame({"id": [3, 4], "val": ["c", "d"]})
        mock_engine = MagicMock()
        mock_conn = MagicMock()
        mock_conn.__enter__ = MagicMock(return_value=mock_conn)
        mock_conn.__exit__ = MagicMock(return_value=False)
        mock_engine.connect.return_value = mock_conn

        with patch("app.services.exploration_service.build_external_engine", return_value=mock_engine), \
             patch("app.services.exploration_service.get_source_table_ref", return_value="s.t"), \
             patch("app.services.exploration_service.pd.read_sql", return_value=iter([chunk1, chunk2])):
            result = svc.full_scan(config, "s", "t")

        assert result["row_count"] == 4
