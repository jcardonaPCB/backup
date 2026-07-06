from abc import ABC, abstractmethod
from app.dto.app_dtos import AppConfig


class ConfigProvider(ABC):
    """
    This abstract class is the base class for each implementation on how to obtain the config the app uses
    (rules, sources, source_fields, etc.), the 2 examples that comes to mind when I am writing this are local path
    and gs path
    """
    @abstractmethod
    def get_config(self, path: str) -> AppConfig:
        """AppConfig
        Get the config given a path
        :param path: URI where the config file is located
        """
        pass

