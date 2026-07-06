from pydantic import AliasChoices, BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional


class AppSettings(BaseSettings):
    # Configuración de ETCD
    etcd_host: str = "localhost"
    etcd_port: int = 2379
    etcd_user: str | None = None
    etcd_pass: str | None = None
    DB_IAM_USER: Optional[str] = Field(default=None, description="Database IAM user for Cloud SQL authentication")

    # Profiling / reporting API
    api_scheme: str = "http"
    api_host: str = "blooquality-api.bloo.svc"
    api_port: int = 8080
    api_jobs_complete_path: str = "/internal/jobs/complete"
    api_timeout_s: int = 10
    api_retries: int = 3
    api_skip_auth: bool = False

    # Spark read/write partitioning (app/service/spark.py)
    read_partition_size: int = Field(default=10000, description="Target rows per JDBC read partition")
    max_read_partitions: int = Field(default=16, description="Cap on read_table_partitioned partitions — each is a full table scan on Postgres")
    write_partitions: int = Field(default=16, description="Default JDBC write parallelism")
    shuffle_partitions: int = Field(default=64, description="spark.sql.shuffle.partitions")

    # GCS paths — the k8s Job manifest sets these with a JOBS_ prefix; accept both
    # that and the bare name (used in local/.env testing) via AliasChoices. The
    # prefixed alias is listed first so it wins if somehow both are set at once.
    checkpoint_path: str = Field(
        default="gs://internal-infrab/quality/checkpoints",
        validation_alias=AliasChoices("JOBS_CHECKPOINT_PATH", "CHECKPOINT_PATH"),
        description="Base path for per-run Spark eager checkpoints",
    )
    output_bucket: str | None = Field(
        default=None,
        validation_alias=AliasChoices("JOBS_OUTPUT_BUCKET", "OUTPUT_BUCKET"),
        description="GCS path for output.json upload; unset skips the upload",
    )
    diagnosis_failed_records_bucket: str = Field(
        default="gs://blooprod-infra/quality/diagnosis-failed-records",
        validation_alias=AliasChoices("JOBS_DIAGNOSIS_FAILED_RECORDS_BUCKET", "DIAGNOSIS_FAILED_RECORDS_BUCKET"),
        description="GCS resume/findings registry (parquet + _manifest.json per table). "
                     "This job both reads pending manifests to resume/skip diagnosis and "
                     "writes them (fresh-diagnosis registration + pending→remediated flip).",
    )

    # Feature flags
    enable_versioned_fixed_tables: bool = Field(
        default=False, 
        description="Also create incremental {table}_fixed_v1, _v2... snapshots alongside the canonical upsert")

    # Config source override (app/di/container.py) — "gcs" | "local" | None (auto-detect from path)
    config_source: str | None = None

    # k8s pod identity, used for job-completion reporting; falls back to the Spark
    # application ID when unset (see main.py)
    hostname: str | None = None

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding='utf-8',
        case_sensitive=False,
        extra='ignore'
    )



class CLIArgs(BaseModel):
    path: str
    tenant: str
    target_schema: str = "bq_results"
    source_schema: str = "tenant_data"
    sample_fraction: float = 1.0
