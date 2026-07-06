from pydantic import BaseModel, Field


class DatabaseConfig(BaseModel):
    """
    Basic interface for getting credentials from the config service, aka etcd.
    same as apis config is user or password is not present, is assumed IAM sql connector is used
    prefer the latest, is the recommended way and avoids having plain password on a service
    """
    host: str
    port: int = 5432
    user: str | None = None
    name: str
    password: str | None = Field(alias="pass", default=None)
    ssl_mode: str = "disable"