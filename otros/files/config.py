"""
shared/config.py
────────────────
Configuración centralizada. Todas las variables de entorno del proyecto
viven aquí. Los módulos importan desde este archivo, nunca leen os.environ
directamente.
"""

import os
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Config:
    # ── GCP ───────────────────────────────────────────────────────────────
    project_id: str = field(default_factory=lambda: os.environ["GCP_PROJECT_ID"])
    gcs_bucket: str = field(default_factory=lambda: os.environ["GCS_BUCKET"])

    # ── Kubernetes / Spark ────────────────────────────────────────────────
    k8s_namespace: str = field(default_factory=lambda: os.environ.get("K8S_NAMESPACE", "bloo-spark"))

    # ── PostgreSQL (Cloud SQL) ────────────────────────────────────────────
    # Conexión via Cloud SQL Auth Proxy (recomendado en Cloud Run)
    # o directa con host/port si corres localmente.
    db_host: str     = field(default_factory=lambda: os.environ.get("DB_HOST", "127.0.0.1"))
    db_port: int     = field(default_factory=lambda: int(os.environ.get("DB_PORT", "5432")))
    db_name: str     = field(default_factory=lambda: os.environ["DB_NAME"])
    db_user: str     = field(default_factory=lambda: os.environ["DB_USER"])
    db_password: str = field(default_factory=lambda: os.environ["DB_PASSWORD"])

    # Cloud SQL instance connection name (para Auth Proxy en Cloud Run)
    # Formato: "project:region:instance"
    cloudsql_instance: str = field(
        default_factory=lambda: os.environ.get("CLOUDSQL_INSTANCE", "")
    )

    # ── Tracker (Fase 1) ──────────────────────────────────────────────────
    lookback_hours: int         = field(default_factory=lambda: int(os.environ.get("LOOKBACK_HOURS", "4")))
    cadvisor_delay_minutes: int = field(default_factory=lambda: int(os.environ.get("CADVISOR_DELAY_MINUTES", "65")))
    tracker_interval_min: int   = field(default_factory=lambda: int(os.environ.get("TRACKER_INTERVAL_MIN", "30")))

    # ── Token engine (Fase 2) ─────────────────────────────────────────────
    # Valor monetario de 1 token en USD.
    # Calibrar con el script de calibración; actualizar aquí o en env var.
    token_value_usd: float = field(
        default_factory=lambda: float(os.environ.get("TOKEN_VALUE_USD", "0.011"))
    )

    # Pesos relativos de CPU y RAM en el cálculo de tokens.
    # Por defecto: CPU pesa 70%, RAM 30% del costo total.
    token_weight_cpu: float = field(
        default_factory=lambda: float(os.environ.get("TOKEN_WEIGHT_CPU", "0.70"))
    )
    token_weight_ram: float = field(
        default_factory=lambda: float(os.environ.get("TOKEN_WEIGHT_RAM", "0.30"))
    )

    # Precios de infraestructura GKE (para calcular OPEX real)
    price_cpu_per_sec: float    = field(default_factory=lambda: float(os.environ.get("PRICE_CPU_PER_SEC", "0.000011")))
    price_ram_per_gb_sec: float = field(default_factory=lambda: float(os.environ.get("PRICE_RAM_PER_GB_SEC", "0.0000025")))

    # ── GCS keys ──────────────────────────────────────────────────────────
    @property
    def gcs_spark_processed_key(self) -> str:
        return "spark_tracker/processed_selectors.json"

    @property
    def gcs_spark_csv_key(self) -> str:
        return "spark_tracker/cost_history.csv"

    @property
    def gcs_sql_last_run_key(self) -> str:
        return "cloudsql_tracker/last_run.json"

    @property
    def gcs_sql_csv_key(self) -> str:
        return "cloudsql_tracker/cost_history.csv"

    # ── Labels de Kubernetes (Fase 1) ─────────────────────────────────────
    # Nombres canónicos de los labels que DEBEN existir en toda SparkApplication.
    LABEL_TENANT_ID: str  = "token-platform/tenant-id"
    LABEL_JOB_TYPE: str   = "token-platform/job-type"
    LABEL_JOB_NAME: str   = "token-platform/job-name"

    # Label nativo del operador Spark (no modificar)
    LABEL_SPARK_SELECTOR: str = "spark-app-selector"


# Instancia global — importar esta en todos los módulos
cfg = Config()
