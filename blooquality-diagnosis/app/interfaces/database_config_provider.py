from abc import ABC, abstractmethod

from app.config.database_config import DatabaseConfig

"""
I generally dont tend to be this picky programming but blooquality tends to be very hard to deal with
"""
class DatabaseConfigProvider(ABC):
    @abstractmethod
    def get_db_config(self, tenant: str) -> DatabaseConfig:
        pass
