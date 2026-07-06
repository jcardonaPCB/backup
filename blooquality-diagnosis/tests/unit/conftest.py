import json
import warnings
from time import sleep

import etcd3
import pytest
import sqlalchemy
from pydantic import BaseModel
from sqlalchemy import text
from testcontainers.core.container import DockerContainer
from testcontainers.postgres import PostgresContainer
from unittest.mock import MagicMock
import uuid


class EtcdContainer(BaseModel):
    host: str
    port: int


@pytest.fixture(scope="session")
def etcd_container():

    container = (
        DockerContainer("quay.io/coreos/etcd:v3.6.3")
            .with_exposed_ports(2379)
            .with_env("ALLOW_NONE_AUTHENTICATION", "yes")
            .with_env("ETCD_ADVERTISE_CLIENT_URLS", "http://0.0.0.0:2379")
            .with_env("ETCD_LISTEN_CLIENT_URLS", "http://0.0.0.0:2379")
    )
    container.start()
    sleep(3) # just in case
    yield EtcdContainer(host=container.get_container_host_ip(), port=container.get_exposed_port(2379))
    container.stop()


@pytest.fixture(scope="session")
def postgres_container(etcd_container):
    """Start a RabbitMQ container for all tests."""
    with PostgresContainer("postgres:17") as postgres:
        creds = {
            "user": postgres.username,
            "pass": postgres.password,
            "host": f"{postgres.get_container_host_ip()}:{postgres.get_exposed_port(5432)}",
            "name": postgres.dbname
        }

        client = etcd3.client(host=etcd_container.host, port=etcd_container.port)
        client.put(f"/blooquality/config_db/testbloo", json.dumps(creds))
        engine = sqlalchemy.create_engine(postgres.get_connection_url())

        with engine.begin() as conn:
            conn.execute(text(
                """
                    CREATE schema tenant_data;
                
                    CREATE TABLE tenant_data.users(
                        id serial primary key,
                        name text,
                        email text
                    );
                
                    INSERT into tenant_data.users(name, email) VALUES 
                        ('Miguel', 'mcasalins@procibernetica.com'),
                        (NULL, 'kcarol@procibernetica.com'),
                        ('Angel', 'aangel@procibernetica.com'),
                        ('Sindy', NULL),
                        ('Andres', 'aandresprocibernetica.com');
                        
                    
                    -- spark doesnt enforces constraints, create indexes or uniques so, is better to create a migration for this
                    CREATE SCHEMA bq_results;
                    
                    CREATE TABLE bq_results.d_control(
                      run_id UUID PRIMARY KEY NOT NULL,
                      timestamp TIMESTAMP NOT NULL DEFAULT NOW(),
                      data_source_name TEXT NOT NULL,
                      scan_results JSONB NOT NULL,
                      has_errors BOOLEAN NOT NULL,
                      has_warnings BOOLEAN NOT NULL,
                      has_failures BOOLEAN NOT NULL,
                      total_checks INT NOT NULL,
                      total_failed INT NOT NULL
                    );
                    
                    CREATE TABLE bq_results.diagnosis(
                      id SERIAL PRIMARY KEY NOT NULL,
                      run_id UUID REFERENCES bq_results.d_control(run_id),
                      rule_id BIGINT NOT NULL,
                      column_name TEXT NOT NULL,
                      source TEXT NOT NULL,
                      passed_count INT NOT NULL,
                      failed_count INT NOT NULL,
                      invalid_count INT NOT NULL,
                      warning_count INT NOT NULL,
                      row_count BIGINT NOT NULL,
                      failed_percent FLOAT NOT NULL,
                      outcome TEXT NOT NULL
                    );
                    
                    CREATE INDEX idx_diagnosis_column_name ON bq_results.diagnosis(column_name);
                    CREATE INDEX idx_diagnosis_source ON bq_results.diagnosis(source);
                """
            ))

        yield postgres


@pytest.fixture(autouse=True)
def setup_test_env(etcd_container, postgres_container, monkeypatch):
    """
    Fixture that ensures the containers are started *before* tests,
    and env vars are in place so Pydantic Settings doesn't crash.
    """
    monkeypatch.setenv("PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION", "python")
    monkeypatch.setenv("ETCD_HOST", etcd_container.host)
    monkeypatch.setenv("ETCD_PORT", str(etcd_container.port))
    warnings.filterwarnings("ignore", category=UserWarning, module="google.protobuf")
    warnings.filterwarnings("ignore", category=Warning, module="etcd3")
    warnings.filterwarnings("ignore", category=Warning, module="etcd3rpc")
    yield
@pytest.fixture
def mock_spark_service():
    """Fixture para tests unitarios: Simula Spark sin usar Docker."""
    service = MagicMock()
    service.write_table.return_value = None
    return service

@pytest.fixture
def writer(mock_spark_service):
    """
    Fixture para tests unitarios: Crea el ResultsWriter con un UUID 
    y mocks, saltándose la necesidad de Postgres real.
    """
    from app.diagnosis import ResultsWriter
    return ResultsWriter(
        spark_service=mock_spark_service,
        session=MagicMock(),        # Aquí usamos un Mock en lugar de postgres_container
        run_id=str(uuid.uuid4())    # El UUID que requiere tu clase
    )