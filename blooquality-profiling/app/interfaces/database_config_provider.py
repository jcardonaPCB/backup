from abc import ABC, abstractmethod

from app.config.database_config import DatabaseConfig


class DatabaseConfigProvider(ABC):
    @abstractmethod
    def get_db_config(self, tenant: str) -> DatabaseConfig:
        pass