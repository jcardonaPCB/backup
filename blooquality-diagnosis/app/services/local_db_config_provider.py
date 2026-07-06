import os

from app.config.database_config import DatabaseConfig
from app.interfaces.database_config_provider import DatabaseConfigProvider


class LocalDatabaseConfigProvider(DatabaseConfigProvider):
    """Reads DB config from environment variables for local development."""

    def get_db_config(self, tenant: str) -> DatabaseConfig:
        return DatabaseConfig(
            host=os.environ["DB_HOST"],
            port=int(os.getenv("DB_PORT", "5432")),
            name=os.environ["DB_NAME"],
            user=os.getenv("DB_USER"),
            **{"pass": os.getenv("DB_PASS")},
        )
