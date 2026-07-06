"""
Prueba de integración local: lee catalog_test (Docker :5432) e importa a bloo-dev (:5434).

Requisitos:
  - Docker postgres corriendo en 127.0.0.1:5432 (catalog_test)
  - Cloud SQL proxy corriendo en 127.0.0.1:5434 (bloodev-proci:us-east1:bloo-dev)

Uso:
  python test_local_to_bloodev.py
"""
import os
import time
import sqlalchemy
import pg8000

os.environ.setdefault("CATALOG_SCHEMA", "bq_catalog")
os.environ.setdefault("ENVIRONMENT", "test")

# ---------------------------------------------------------------------------
# Engines
# ---------------------------------------------------------------------------

def make_engine(host, port, user, password, database):
    def creator():
        return pg8000.connect(host=host, port=port, user=user, password=password, database=database)
    return sqlalchemy.create_engine("postgresql+pg8000://", creator=creator, pool_pre_ping=True)


source_engine  = make_engine("127.0.0.1", 5432, "postgres", "postgres", "catalog_test")
internal_engine = make_engine("127.0.0.1", 5434, "bc-back",
                               "hB3omSjrCd3yBTRJLl0Et7Zewqx3hgWViVOTJnnC54I=",
                               "blooquality-dev4")

# ---------------------------------------------------------------------------
# Source config (catalog_test)
# ---------------------------------------------------------------------------

from app.dto.connection_models import ConnectionConfig

source_config = ConnectionConfig(
    engine_type="postgresql",
    host="127.0.0.1",
    port=5432,
    database="catalog_test",
    username="postgres",
    password="postgres",
    schema_name="tenant_data",
)


def poll_job(svc, job_id, timeout=20):
    deadline = time.time() + timeout
    while time.time() < deadline:
        job = svc.job_status(internal_engine, job_id)
        if job and job["status"] in ("done", "failed"):
            return job
        time.sleep(0.5)
    raise TimeoutError(f"Job {job_id} no terminó en {timeout}s")


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

def test_conectividad():
    print("\n=== 1. Conectividad ===")
    with source_engine.connect() as conn:
        n = conn.execute(sqlalchemy.text("SELECT COUNT(*) FROM tenant_data.test_products")).scalar()
    print(f"  catalog_test.tenant_data.test_products: {n} filas OK")

    with internal_engine.connect() as conn:
        v = conn.execute(sqlalchemy.text("SELECT version()")).scalar()
    print(f"  bloo-dev: {v[:40]} OK")


def test_exploration():
    print("\n=== 2. ExplorationService ===")
    from app.services.exploration_service import ExplorationService
    svc = ExplorationService()

    schemas = svc.list_schemas(source_config)
    assert "tenant_data" in schemas, f"tenant_data no encontrado en: {schemas}"
    print(f"  list_schemas: {schemas} OK")

    tables = svc.list_tables(source_config, "tenant_data")
    assert "test_products" in tables
    print(f"  list_tables: {tables} OK")

    preview = svc.preview(source_config, "tenant_data", "test_products", limit=3)
    assert len(preview["rows"]) <= 3
    print(f"  preview: {len(preview['rows'])} filas, columnas: {preview['columns']} OK")


def test_bloo_audit():
    print("\n=== 3. MetadataService — bloo_audit ===")
    from app.services.metadata_service import MetadataService
    svc = MetadataService(catalog_schema="bq_catalog")

    result = svc.bloo_audit(source_config, "tenant_data")
    print(f"  bloo_audit: {result} OK")
    assert result["tables_cataloged"] >= 1


def test_import():
    print("\n=== 4. IngestionService — import catalog_test → bloo-dev ===")
    from app.services.ingestion_service import IngestionService
    svc = IngestionService(catalog_schema="bq_catalog", data_schema="tenant_data")

    # Limpiar tabla destino si existe
    with internal_engine.begin() as conn:
        conn.execute(sqlalchemy.text("DROP TABLE IF EXISTS tenant_data.test_products_from_local"))

    result = svc.create_import_job(
        internal_engine, source_config,
        "tenant_data", "test_products", "test_products_from_local", "overwrite"
    )
    print(f"  job creado: {result}")
    assert "job_id" in result

    job = poll_job(svc, result["job_id"])
    print(f"  job finalizado: status={job['status']}, row_count={job.get('row_count')}")
    assert job["status"] == "done", f"Job falló: {job.get('error_msg')}"
    assert job["row_count"] == 5


def test_verify_in_bloodev():
    print("\n=== 5. Verificar datos en bloo-dev ===")
    with internal_engine.connect() as conn:
        count = conn.execute(sqlalchemy.text(
            "SELECT COUNT(*) FROM tenant_data.test_products_from_local"
        )).scalar()
        rows = conn.execute(sqlalchemy.text(
            "SELECT name, category FROM tenant_data.test_products_from_local ORDER BY name"
        )).fetchall()
    print(f"  Filas importadas: {count}")
    for r in rows:
        print(f"    {r[0]} | {r[1]}")
    assert count == 5

    with internal_engine.connect() as conn:
        reg = conn.execute(sqlalchemy.text(
            "SELECT target_table, status, row_count FROM bq_catalog.table_registry "
            "WHERE target_table='test_products_from_local'"
        )).fetchone()
    print(f"  Registry: {reg} OK")
    assert reg is not None and reg[1] == "IMPORTED"


def test_snapshot_in_bloodev():
    print("\n=== 6. MetadataService — snapshot en bloo-dev ===")
    from app.services.metadata_service import MetadataService
    svc = MetadataService(catalog_schema="bq_catalog")

    result = svc.snapshot(source_config, internal_engine, "tenant_data")
    print(f"  snapshot: {result} OK")
    assert result["total_fields_saved"] >= 6


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    try:
        test_conectividad()
        test_exploration()
        test_bloo_audit()
        test_import()
        test_verify_in_bloodev()
        test_snapshot_in_bloodev()
        print("\nOK Todos los tests pasaron — datos escritos en bloo-dev (blooquality-dev4)")
    except AssertionError as e:
        print(f"\nFAIL Assertion fallida: {e}")
        raise
    except Exception as e:
        print(f"\nFAIL Error: {e}")
        raise
    finally:
        source_engine.dispose()
        internal_engine.dispose()
