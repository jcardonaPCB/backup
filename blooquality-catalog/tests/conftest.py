"""
Fixtures globales de pytest para blooquality-catalog.

- Fixtures de scope 'session' para objetos costosos.
- Mocks de Settings para aislar tests de Secret Manager y Cloud SQL.
- Mock de engine/conexion SQLAlchemy para tests unitarios sin DB real.
- Fixtures de ConnectionConfig y Dispatcher para tests de servicios.
"""
import sys
import pytest
from unittest.mock import MagicMock, patch

# functions_framework no esta disponible en el entorno de tests; mock before main.py import
_ff_mock = MagicMock()
_ff_mock.http = lambda f: f   # identity decorator so blooquality_catalog stays callable
sys.modules.setdefault("functions_framework", _ff_mock)

from settings import Settings
from app.dto.connection_models import ConnectionConfig


# ---------------------------------------------------------------------------
# Settings mock
# ---------------------------------------------------------------------------

@pytest.fixture
def test_settings() -> Settings:
    """
    Instancia de Settings con valores de prueba.
    No requiere variables de entorno ni Secret Manager.
    """
    return Settings(
        environment="test",
        debug=True,
        api_key="test-api-key-1234",
        instance_connection_name="test:us-east1:test",
        db_name="test_db",
        db_user="test_user",
        catalog_schema="bq_catalog",
    )


@pytest.fixture
def test_settings_no_auth() -> Settings:
    """Settings sin API Key configurada (autenticacion deshabilitada)."""
    return Settings(
        environment="test",
        debug=True,
        api_key="",
        catalog_schema="bq_catalog",
    )


# ---------------------------------------------------------------------------
# Mock de conexion SQLAlchemy
# ---------------------------------------------------------------------------

@pytest.fixture
def mock_conn():
    """Conexion SQLAlchemy mockeada para tests unitarios."""
    conn = MagicMock()
    conn.__enter__ = MagicMock(return_value=conn)
    conn.__exit__ = MagicMock(return_value=False)
    return conn


@pytest.fixture
def mock_engine(mock_conn):
    """
    Engine SQLAlchemy mockeado.
    engine.connect() y engine.begin() retornan el mock_conn como context manager.
    """
    engine = MagicMock()
    engine.connect.return_value = mock_conn
    engine.begin.return_value = mock_conn
    return engine


# ---------------------------------------------------------------------------
# Helper: construir resultado mock de SQLAlchemy
# ---------------------------------------------------------------------------

def make_mock_result(rows: list, column_names: list = None) -> MagicMock:
    """
    Crea un resultado mock de SQLAlchemy con filas con atributos por nombre.

    Args:
        rows: Lista de listas/tuplas con los valores de cada fila.
        column_names: Lista de nombres de columnas (para acceso por atributo).

    Returns:
        MagicMock que se comporta como el resultado de conn.execute().

    Ejemplo:
        result = make_mock_result(
            rows=[("id", "integer"), ("name", "text")],
            column_names=["column_name", "data_type"]
        )
        conn.execute.return_value = result
    """
    mock_rows = []
    for row_data in rows:
        row = MagicMock()
        # Acceso por indice (row[0], row[1])
        row.__getitem__ = lambda self, i, _r=row_data: _r[i]
        # Acceso por atributo si se proveen nombres de columnas
        if column_names:
            for i, col in enumerate(column_names):
                setattr(row, col, row_data[i])
        mock_rows.append(row)

    result = MagicMock()
    result.fetchall.return_value = mock_rows
    result.__iter__ = MagicMock(return_value=iter(mock_rows))
    if column_names:
        result.keys.return_value = column_names
    return result


# ---------------------------------------------------------------------------
# Fixture: patch de get_settings en el modulo main
# ---------------------------------------------------------------------------

@pytest.fixture
def patch_settings(test_settings):
    """Parchea get_settings() para que retorne test_settings en todos los modulos."""
    with patch("settings.get_settings", return_value=test_settings), \
         patch("main.get_settings", return_value=test_settings):
        yield test_settings


@pytest.fixture
def patch_settings_no_auth(test_settings_no_auth):
    """Parchea get_settings() con settings sin autenticacion."""
    with patch("settings.get_settings", return_value=test_settings_no_auth), \
         patch("main.get_settings", return_value=test_settings_no_auth):
        yield test_settings_no_auth


# ---------------------------------------------------------------------------
# ConnectionConfig fixture
# ---------------------------------------------------------------------------

@pytest.fixture
def pg_config() -> ConnectionConfig:
    """ConnectionConfig valida para postgresql (sin DB real)."""
    return ConnectionConfig(
        engine_type="postgresql",
        host="localhost",
        database="testdb",
        username="testuser",
        password="testpass",
    )


# ---------------------------------------------------------------------------
# Dispatcher fixture con servicios mockeados
# ---------------------------------------------------------------------------

@pytest.fixture
def mock_dispatcher(pg_config):
    """
    Dispatcher con todos los servicios internos reemplazados por MagicMocks.
    Util para tests que validan routing y logica de dispatch sin DB real.
    """
    from app.api.dispatcher import Dispatcher

    test_settings = Settings(
        environment="test",
        api_key="",
        catalog_schema="bq_catalog",
        data_schema="tenant_data",
        gcp_project_id="test-project",
    )

    with patch("app.api.dispatcher.get_settings", return_value=test_settings), \
         patch("app.api.dispatcher.SecretManagerClient"):
        d = Dispatcher(MagicMock())

    d._conn = MagicMock()
    d._explore = MagicMock()
    d._meta = MagicMock()
    d._ingest = MagicMock()
    d._conn.resolve.return_value = pg_config
    return d
