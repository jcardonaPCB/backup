"""Modelo de conexion a fuentes de datos externas.

ConnectionConfig valida los parametros de conexion para cualquier motor soportado.
Las credenciales nunca se almacenan en BD — solo en GCP Secret Manager.
"""
from typing import Optional

from pydantic import BaseModel, field_validator, model_validator

from app.dto.validators import pg_id as _pg_id

SUPPORTED_ENGINES = {
    "postgresql", "mysql", "mariadb", "mssql", "oracle", "mongodb", "sqlite",
}

NOSQL_ENGINES = {"mongodb"}
NO_SCHEMA_ENGINES = {"mysql", "mariadb", "mongodb", "sqlite"}


class ConnectionConfig(BaseModel):
    """
    Parametros de conexion a una fuente de datos externa.

    SQL (via SQLAlchemy):
        postgresql  host, port(5432), database, username, password, schema_name(opt)
        mysql       host, port(3306), database, username, password
        mariadb     host, port(3306), database, username, password
        mssql       host, port(1433), database, username, password, schema_name(opt)
        oracle      host, port(1521), database/SID, username, password, service_name(opt)
        sqlite      database (ruta al archivo .db)

    NoSQL (via pymongo):
        mongodb     host, port(27017), database, username(opt), password(opt)
    """

    engine_type: str
    host: str = ""
    port: Optional[int] = None
    database: str
    username: str = ""
    password: str = ""
    schema_name: str = ""
    service_name: str = ""

    @field_validator("engine_type")
    @classmethod
    def validate_engine(cls, v: str) -> str:
        engine = v.strip().lower()
        if engine not in SUPPORTED_ENGINES:
            raise ValueError(f"engine_type '{v}' no soportado. Opciones: {sorted(SUPPORTED_ENGINES)}")
        return engine

    @field_validator("schema_name")
    @classmethod
    def validate_schema(cls, v: str) -> str:
        return _pg_id(v, "source.schema_name") if v else v

    @model_validator(mode="after")
    def validate_required_for_engine(self) -> "ConnectionConfig":
        engine = self.engine_type
        if engine == "sqlite":
            if not self.database:
                raise ValueError("database (ruta al .db) es requerido para sqlite")
            return self
        if not self.host:
            raise ValueError(f"host es requerido para engine_type '{engine}'")
        if not self.database:
            raise ValueError("database es requerido")
        if engine not in ("mongodb",) and not self.username:
            raise ValueError(f"username es requerido para engine_type '{engine}'")
        return self
