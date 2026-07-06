import os

from pydantic import BaseModel
from pydantic_settings import BaseSettings, SettingsConfigDict


class AppSettings(BaseSettings):
    etcd_host: str | None = None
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

    service_account: str | None = os.getenv("SERVICE_ACCOUNT") or os.getenv("DB_IAM_USER")

    # GKE node pool name to pin Spark driver + executor pods.
    # Maps to spark.kubernetes.{driver,executor}.node.selector.cloud.google.com/gke-nodepool
    # Set via SPARK_NODE_POOL env var in the K8s Pod/Job spec.
    spark_node_pool: str | None = None

    # JDBC read parallelism. Each partition opens one DB connection in parallel.
    # jdbc_partition_rows: target rows per partition (lower = more partitions).
    # jdbc_max_partitions: hard cap; set to 2× executor cores.
    jdbc_partition_rows: int = 500_000
    jdbc_max_partitions: int = 16

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

class CLIArgs(BaseModel):
    path: str
    tenant: str
