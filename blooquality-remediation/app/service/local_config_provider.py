from app.dto.app_dto import AppConfig
from app.interfaces.config_provider import ConfigProvider
import json

from app.utils.app_logger import logger


class LocalConfigProvider(ConfigProvider):
    def get_config(self, path: str) -> AppConfig:
        logger.debug(f"Loading config from local path: {path}")
        with open(path, encoding='utf-8') as config:
            raw = json.load(config)
            return AppConfig(**raw)