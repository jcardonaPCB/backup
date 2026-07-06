"""
Configuracion centralizada usando pydantic-settings.

Variables se cargan desde: variables de entorno > archivo .env > valores por defecto.
La conexion a Cloud SQL usa el Cloud SQL Python Connector con autenticacion IAM,
eliminando la necesidad de password en la base de datos.

Para desarrollo local, crear un archivo .env con las variables necesarias.
"""
import logging
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger(__name__)


class Settings(BaseSettings):
    """
    Configuracion de la aplicacion cargada desde entorno / .env.

    Campos de autenticacion:
        api_key: Si esta configurado, todas las requests deben incluir
                 el header 'X-API-Key' con este valor. Si esta vacio,
                 la autenticacion por API Key esta deshabilitada (solo dev).

    Campos de base de datos:
        instance_connection_name: Nombre de conexion de Cloud SQL
                                  (formato: proyecto:region:instancia).
        db_name: Nombre de la base de datos PostgreSQL.
        db_user: Usuario IAM de la base de datos
                 (formato: service-account@project.iam).

    Campos de gobernanza:
        catalog_schema: Schema de PostgreSQL donde viven las tablas de
                        catalogo (field_snapshots, catalog_changes).
    """

    # Entorno
    environment: str = "production"
    debug: bool = False

    # Autenticacion de la API
    api_key: str = ""

    # Cloud SQL
    instance_connection_name: str = "blooprod:us-east1:blooprod"
    db_name: str = "demo_bq"
    db_user: str = "catalog"
    db_password: str = ""
    db_host: str = ""
    db_port: int = 5432

    # Gobernanza: schemas de PostgreSQL
    catalog_schema: str = "bq_catalog"   # metadatos: field_snapshots, catalog_changes, table_registry
    data_schema: str = "tenant_data"     # tablas importadas desde fuentes externas

    # GCP proyecto (para Secret Manager)
    # Si esta vacio, se deriva del instance_connection_name (formato proyecto:region:instancia)
    gcp_project_id: str = ""

    # GCS (opcional)
    gcs_bucket_name: str = ""
    gcs_path_new: str = "versionamiento/nuevos"
    gcs_path_old: str = "versionamiento/antiguos"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    def get_db_creator(self):
        """
        Retorna una funcion creator para SQLAlchemy que usa el Cloud SQL
        Python Connector con autenticacion IAM (sin password).
        """
        if self.db_host and self.db_password:
            import pg8000

            def creator():
                return pg8000.connect(
                    host=self.db_host,
                    port=self.db_port,
                    user=self.db_user,
                    password=self.db_password,
                    dbname=self.db_name,
                )

            return creator
        else:
            from google.cloud.sql.connector import Connector

            connector = Connector()

            def creator():
                return connector.connect(
                    self.instance_connection_name,
                    "pg8000",
                    user=self.db_user,
                    db=self.db_name,
                    enable_iam_auth=True,
                )

            return creator


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Retorna la instancia singleton de Settings (cacheada)."""
    s = Settings()
    if not s.gcp_project_id and s.instance_connection_name:
        object.__setattr__(s, "gcp_project_id", s.instance_connection_name.split(":")[0])
    return s
