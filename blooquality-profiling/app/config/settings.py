from pydantic import BaseModel
from pydantic_settings import BaseSettings, SettingsConfigDict


class AppSettings(BaseSettings):
    # Configuración de ETCD
    etcd_host: str = "etcd.blooinfra.svc"
    etcd_port: int = 2379
    etcd_user: str | None = None
    etcd_pass: str | None = None

    # Reporting API
    api_scheme: str = "http"
    api_host: str = "blooquality-api.bloo.svc"
    api_port: int = 8080
    api_jobs_complete_path: str = "/internal/jobs/complete"
    api_timeout_s: int = 10
    api_retries: int = 3
    api_skip_auth: bool = False  # True en dev local (sin GCP metadata server)

    # Configuración de Spark
    spark_version: str = "3.5"
    protocol_buffers_python_implementation: str = "python"

    # JDBC read parallelism — cada partición abre una conexión DB en paralelo.
    # jdbc_partition_rows: filas objetivo por partición (menor = más particiones).
    # jdbc_max_partitions: tope duro; recomendado 2× executor cores.
    jdbc_partition_rows: int = 500_000
    jdbc_max_partitions: int = 16

    # Ambiente de ejecución. "sandbox" habilita la fase de autodiagnosis LLM.
    # En producción no se define → default "production" → LLM nunca corre.
    blooquality_env: str = "production"

    # LLM — pod Ollama en el cluster (namespace ml). Solo activo en sandbox.
    llm_server_url: str = "http://gemma4-e2b-service.ml.svc.cluster.local"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"  # Ignora variables extra no definidas
    )


class CLIArgs(BaseModel):
    source_table: str
    target_schema: str = "bq_results"  # aceptado para compatibilidad con K8s; siempre se usa TARGET_SCHEMA
    sample_fraction: float
    tenant: str
    source_id: int | None = None  # ID bq_internal.source — activa autodiagnosis LLM si se provee
