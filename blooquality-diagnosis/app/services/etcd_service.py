import etcd3
from injector import inject
from app.config.database_config import DatabaseConfig
from app.config.settings import AppSettings
from app.interfaces.database_config_provider import DatabaseConfigProvider
from app.utils.app_logger import logger

"""
It doesnt make much sense to cache the response from etcd, this is because, the app runs once and shutdowns
"""
class EtcdService(DatabaseConfigProvider):
    @inject
    def __init__(self, settings: AppSettings):
        if settings.etcd_host is None:
            raise RuntimeError("ETCD_HOST is required when using EtcdService (CONFIG_SOURCE=gcs)")
        if settings.etcd_user is None or settings.etcd_pass is None:
            self.client = etcd3.client(host=settings.etcd_host, port=settings.etcd_port)
        else:
            self.client = etcd3.client(host=settings.etcd_host, port=settings.etcd_port, user=settings.etcd_user, password=settings.etcd_pass)

    def get_key_json(self, key: str) -> str:
        value, _ = self.client.get(key)
        if value is None:
            logger.error(f"Bad config when trying to access the {key} key")
            raise ValueError("No value in etcd for key")

        return value.decode('utf-8')

    def get_db_config(self, tenant: str):
        return DatabaseConfig.model_validate_json(self.get_key_json(f"/blooquality/config_db/{tenant}"))