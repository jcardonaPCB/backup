import json
from app.dto.app_dto import AppConfig
from app.interfaces.config_provider import ConfigProvider
from app.utils.app_logger import logger
from google.cloud import storage



class GCSConfigProvider(ConfigProvider):
    def get_config(self, path: str) -> AppConfig:
        logger.debug(f"Getting config from GCS with: {path}")
        if not path.startswith("gs://"):
            raise ValueError("Path is not a gs path")
        bucket_name, blob_name = path.replace("gs://", "").split("/", 1)
        client = storage.Client()
        bucket = client.bucket(bucket_name)
        blob = bucket.blob(blob_name)
        data: dict = json.loads(blob.download_as_text())


        return AppConfig(
            rules=data.get("rules", []),
            sources=data.get("sources", []),
            imported=data.get("imported", []),
        )