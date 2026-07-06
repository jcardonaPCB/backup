"""
Tests end-to-end de blooquality-catalog contra DB local Docker.

Los tests llaman los servicios directamente (sin Dispatcher ni GCP Secret Manager)
para verificar el comportamiento real contra la DB.

DB     : catalog_test  (postgres:17 en localhost:5432  user/pass: postgres/postgres)
Schema : tenant_data   — datos de prueba (test_products, 5 filas)
Schema : bq_catalog    — tablas de catálogo

Para correr:
    cd blooquality-catalog
    pytest tests/test_e2e_catalog.py -v
"""
import time
import os
import pytest
import sqlalchemy

os.environ.setdefault("DB_HOST", "localhost")
os.environ.setdefault("DB_PORT", "5432")
os.environ.setdefault("DB_NAME", "catalog_test")
os.environ.setdefault("DB_USER", "postgres")
os.environ.setdefault("DB_PASSWORD", "postgres")
os.environ.setdefault("CATALOG_SCHEMA", "bq_catalog")
os.environ.setdefault("API_KEY", "")
os.environ.setdefault("ENVIRONMENT", "test")


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture(scope="session")
def local_config():
    """ConnectionConfig apuntando a catalog_test en Docker local."""
    from app.dto.connection_models import ConnectionConfig
    return ConnectionConfig(
        engine_type="postgresql",
        host="localhost",
        port=5432,
        database="catalog_test",
        username="postgres",
        password="postgres",
        schema_name="tenant_data",
    )


@pytest.fixture(scope="session")
def e2e_engine():
    """Engine SQLAlchemy real conectado a catalog_test (pg8000)."""
    import pg8000

    def creator():
        return pg8000.connect(
            host="localhost", port=5432,
            user="postgres", password="postgres",
            database="catalog_test",
        )

    engine = sqlalchemy.create_engine("postgresql+pg8000://", creator=creator, pool_pre_ping=True)
    yield engine
    engine.dispose()


@pytest.fixture(autouse=True)
def limpiar_catalog(e2e_engine):
    """Trunca tablas de catálogo antes de cada test para evitar colisiones."""
    with e2e_engine.begin() as conn:
        conn.execute(sqlalchemy.text("TRUNCATE bq_catalog.field_snapshots RESTART IDENTITY CASCADE"))
        conn.execute(sqlalchemy.text("TRUNCATE bq_catalog.catalog_changes  RESTART IDENTITY CASCADE"))
        conn.execute(sqlalchemy.text("TRUNCATE bq_catalog.table_registry   RESTART IDENTITY CASCADE"))
        conn.execute(sqlalchemy.text("TRUNCATE bq_catalog.import_jobs      RESTART IDENTITY CASCADE"))
        conn.execute(sqlalchemy.text("TRUNCATE bq_catalog.connections      RESTART IDENTITY CASCADE"))
        # Limpiar tablas importadas dinámicamente
        for tbl in ("test_products_imported",):
            conn.execute(sqlalchemy.text(f"DROP TABLE IF EXISTS tenant_data.{tbl}"))
    yield


def _poll_job(svc, engine, job_id: str, timeout: int = 10) -> dict:
    """Espera hasta que el job termine (done/failed) con timeout en segundos."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        job = svc.job_status(engine, job_id)
        if job and job["status"] in ("done", "failed"):
            return job
        time.sleep(0.3)
    raise TimeoutError(f"Job {job_id} no terminó en {timeout}s")


# ---------------------------------------------------------------------------
# 1. Conectividad básica
# ---------------------------------------------------------------------------

class TestConectividadDB:

    def test_tabla_test_products_existe_con_5_filas(self, e2e_engine):
        with e2e_engine.connect() as conn:
            count = conn.execute(
                sqlalchemy.text("SELECT COUNT(*) FROM tenant_data.test_products")
            ).scalar()
        assert count == 5

    def test_columnas_esperadas(self, e2e_engine):
        with e2e_engine.connect() as conn:
            cols = [r[0] for r in conn.execute(
                sqlalchemy.text(
                    "SELECT column_name FROM information_schema.columns "
                    "WHERE table_schema='tenant_data' AND table_name='test_products' "
                    "ORDER BY ordinal_position"
                )
            ).fetchall()]
        assert cols == ["id", "name", "category", "price", "stock", "created_at"]

    def test_schemas_existen(self, e2e_engine):
        with e2e_engine.connect() as conn:
            schemas = {r[0] for r in conn.execute(
                sqlalchemy.text(
                    "SELECT schema_name FROM information_schema.schemata "
                    "WHERE schema_name IN ('bq_catalog','tenant_data')"
                )
            ).fetchall()}
        assert {"bq_catalog", "tenant_data"} <= schemas


# ---------------------------------------------------------------------------
# 2. ExplorationService
# ---------------------------------------------------------------------------

class TestExplorationService:

    @pytest.fixture
    def svc(self):
        from app.services.exploration_service import ExplorationService
        return ExplorationService()

    def test_list_schemas_incluye_tenant_data(self, svc, local_config):
        schemas = svc.list_schemas(local_config)
        assert "tenant_data" in schemas
        assert "bq_catalog" in schemas

    def test_list_tables_tenant_data(self, svc, local_config):
        tables = svc.list_tables(local_config, "tenant_data")
        assert "test_products" in tables

    def test_preview_retorna_filas(self, svc, local_config):
        result = svc.preview(local_config, "tenant_data", "test_products", limit=3)
        assert "columns" in result
        assert "rows" in result
        assert "id" in result["columns"]
        assert len(result["rows"]) <= 3

    def test_preview_tabla_inexistente_lanza_excepcion(self, svc, local_config):
        with pytest.raises(Exception):
            svc.preview(local_config, "tenant_data", "no_existe", limit=5)


# ---------------------------------------------------------------------------
# 3. MetadataService — bloo_audit
# ---------------------------------------------------------------------------

class TestBlooCatalog:

    @pytest.fixture
    def svc(self):
        from app.services.metadata_service import MetadataService
        return MetadataService(catalog_schema="bq_catalog")

    def test_bloo_audit_tenant_data(self, svc, local_config):
        result = svc.bloo_audit(local_config, "tenant_data")
        assert "tables_cataloged" in result
        assert result["tables_cataloged"] >= 1
        assert "fields_cataloged" in result
        assert result["fields_cataloged"] >= 6

    def test_bloo_audit_schema_vacio_retorna_cero(self, svc, local_config):
        import dataclasses, copy
        cfg = copy.copy(local_config)
        # public schema no tiene tablas en catalog_test
        result = svc.bloo_audit(cfg, "public")
        assert result["tables_cataloged"] == 0


# ---------------------------------------------------------------------------
# 4. MetadataService — snapshot
# ---------------------------------------------------------------------------

class TestSnapshot:

    @pytest.fixture
    def svc(self):
        from app.services.metadata_service import MetadataService
        return MetadataService(catalog_schema="bq_catalog")

    def test_snapshot_guarda_campos(self, svc, local_config, e2e_engine):
        result = svc.snapshot(local_config, e2e_engine, "tenant_data")
        assert result["tables_processed"] >= 1
        assert result["total_fields_saved"] >= 6
        assert result["snapshot_version"] == 1

    def test_snapshot_persiste_en_db(self, svc, local_config, e2e_engine):
        svc.snapshot(local_config, e2e_engine, "tenant_data")
        with e2e_engine.connect() as conn:
            count = conn.execute(sqlalchemy.text(
                "SELECT COUNT(*) FROM bq_catalog.field_snapshots "
                "WHERE table_name='test_products' AND schema_name='tenant_data'"
            )).scalar()
        assert count == 6

    def test_snapshot_version_incrementa(self, svc, local_config, e2e_engine):
        svc.snapshot(local_config, e2e_engine, "tenant_data")
        result2 = svc.snapshot(local_config, e2e_engine, "tenant_data")
        assert result2["snapshot_version"] == 2


# ---------------------------------------------------------------------------
# 5. MetadataService — field_tracking
# ---------------------------------------------------------------------------

class TestFieldTracking:

    @pytest.fixture
    def svc(self):
        from app.services.metadata_service import MetadataService
        return MetadataService(catalog_schema="bq_catalog")

    def test_sin_snapshot_previo_todos_campos_son_nuevos(self, svc, local_config, e2e_engine):
        result = svc.field_tracking(local_config, e2e_engine, "tenant_data", "test_products")
        assert result["changes_detected"] == 6

    def test_con_snapshot_previo_no_hay_cambios(self, svc, local_config, e2e_engine):
        svc.snapshot(local_config, e2e_engine, "tenant_data")
        result = svc.field_tracking(local_config, e2e_engine, "tenant_data", "test_products")
        assert result["changes_detected"] == 0

    def test_cambios_persisten_en_catalog_changes(self, svc, local_config, e2e_engine):
        svc.field_tracking(local_config, e2e_engine, "tenant_data", "test_products")
        with e2e_engine.connect() as conn:
            count = conn.execute(sqlalchemy.text(
                "SELECT COUNT(*) FROM bq_catalog.catalog_changes "
                "WHERE table_name='test_products'"
            )).scalar()
        assert count == 6

    def test_tracking_run_id_agrupa_cambios(self, svc, local_config, e2e_engine):
        result = svc.field_tracking(local_config, e2e_engine, "tenant_data", "test_products")
        run_id = result["tracking_run_id"]
        assert run_id is not None
        with e2e_engine.connect() as conn:
            count = conn.execute(sqlalchemy.text(
                "SELECT COUNT(*) FROM bq_catalog.catalog_changes "
                "WHERE tracking_run_id=CAST(:rid AS UUID)"
            ), {"rid": run_id}).scalar()
        assert count == 6


# ---------------------------------------------------------------------------
# 6. IngestionService — import (async)
# ---------------------------------------------------------------------------

class TestIngestionImport:

    @pytest.fixture
    def svc(self):
        from app.services.ingestion_service import IngestionService
        return IngestionService(catalog_schema="bq_catalog", data_schema="tenant_data")

    def test_importa_test_products(self, svc, local_config, e2e_engine):
        result = svc.create_import_job(
            e2e_engine, local_config, "tenant_data", "test_products", "test_products_imported", "overwrite"
        )
        assert "job_id" in result
        job = _poll_job(svc, e2e_engine, result["job_id"])
        assert job["status"] == "done"
        assert job["row_count"] == 5

    def test_tabla_importada_queda_en_tenant_data(self, svc, local_config, e2e_engine):
        result = svc.create_import_job(
            e2e_engine, local_config, "tenant_data", "test_products", "test_products_imported", "overwrite"
        )
        _poll_job(svc, e2e_engine, result["job_id"])
        with e2e_engine.connect() as conn:
            count = conn.execute(sqlalchemy.text(
                "SELECT COUNT(*) FROM tenant_data.test_products_imported"
            )).scalar()
        assert count == 5

    def test_import_skip_si_ya_existe(self, svc, local_config, e2e_engine):
        # Primera importación
        r1 = svc.create_import_job(
            e2e_engine, local_config, "tenant_data", "test_products", "test_products_imported", "overwrite"
        )
        _poll_job(svc, e2e_engine, r1["job_id"])
        # Segunda con skip
        r2 = svc.create_import_job(
            e2e_engine, local_config, "tenant_data", "test_products", "test_products_imported", "skip"
        )
        assert r2.get("_skipped") is True

    def test_importacion_registra_en_table_registry(self, svc, local_config, e2e_engine):
        result = svc.create_import_job(
            e2e_engine, local_config, "tenant_data", "test_products", "test_products_imported", "overwrite"
        )
        _poll_job(svc, e2e_engine, result["job_id"])
        with e2e_engine.connect() as conn:
            row = conn.execute(sqlalchemy.text(
                "SELECT status, row_count FROM bq_catalog.table_registry "
                "WHERE target_table='test_products_imported'"
            )).fetchone()
        assert row is not None
        assert row[0] == "IMPORTED"
        assert row[1] == 5


# ---------------------------------------------------------------------------
# 7. IngestionService — get_registry
# ---------------------------------------------------------------------------

class TestGetRegistry:

    @pytest.fixture
    def svc(self):
        from app.services.ingestion_service import IngestionService
        return IngestionService(catalog_schema="bq_catalog", data_schema="tenant_data")

    def test_registro_vacio_al_inicio(self, svc, e2e_engine):
        entries = svc.get_registry(e2e_engine)
        assert entries == []

    def test_registro_muestra_tabla_importada(self, svc, local_config, e2e_engine):
        result = svc.create_import_job(
            e2e_engine, local_config, "tenant_data", "test_products", "test_products_imported", "overwrite"
        )
        _poll_job(svc, e2e_engine, result["job_id"])
        entries = svc.get_registry(e2e_engine)
        assert len(entries) == 1
        assert entries[0]["target_table"] == "test_products_imported"
        assert entries[0]["status"] == "IMPORTED"
        assert entries[0]["row_count"] == 5


# ---------------------------------------------------------------------------
# 8. IngestionService — update_status
# ---------------------------------------------------------------------------

class TestUpdateStatus:

    @pytest.fixture
    def svc(self):
        from app.services.ingestion_service import IngestionService
        return IngestionService(catalog_schema="bq_catalog", data_schema="tenant_data")

    def _importar(self, svc, local_config, e2e_engine):
        r = svc.create_import_job(
            e2e_engine, local_config, "tenant_data", "test_products", "test_products_imported", "overwrite"
        )
        _poll_job(svc, e2e_engine, r["job_id"])

    def test_actualiza_a_viewed(self, svc, local_config, e2e_engine):
        self._importar(svc, local_config, e2e_engine)
        updated = svc.update_status(e2e_engine, "test_products_imported", "VIEWED")
        assert updated is True

    def test_estado_persiste_en_db(self, svc, local_config, e2e_engine):
        self._importar(svc, local_config, e2e_engine)
        svc.update_status(e2e_engine, "test_products_imported", "VIEWED")
        with e2e_engine.connect() as conn:
            status = conn.execute(sqlalchemy.text(
                "SELECT status FROM bq_catalog.table_registry WHERE target_table='test_products_imported'"
            )).scalar()
        assert status == "VIEWED"

    def test_tabla_no_registrada_retorna_false(self, svc, e2e_engine):
        updated = svc.update_status(e2e_engine, "no_importada", "VIEWED")
        assert updated is False
