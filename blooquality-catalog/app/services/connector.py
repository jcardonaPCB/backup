"""
Factory de engines/clientes para conexiones a fuentes de datos externas.

El motor de DESTINO es siempre el PostgreSQL interno gestionado por settings.py.
Este modulo construye las conexiones para los motores de FUENTE.

Motores SQL  → SQLAlchemy Engine  → build_external_engine(config)
Motores NoSQL → cliente nativo    → build_mongodb_client(config)

Drivers requeridos:
    postgresql  → psycopg2-binary        (ya en requirements.txt)
    mysql       → PyMySQL                (mysql+pymysql)
    mariadb     → PyMySQL                (mysql+pymysql, compatible)
    mssql       → pyodbc                 (requiere ODBC Driver 17 en el host)
    oracle      → oracledb               (python-oracledb, reemplaza cx_Oracle)
    sqlite      → stdlib de Python
    mongodb     → pymongo                (cliente NoSQL, NO SQLAlchemy)
"""
from urllib.parse import quote_plus

import sqlalchemy

from app.utils.logger import get_logger

logger = get_logger(__name__)

# ---------------------------------------------------------------------------
# Tablas de configuracion por motor
# ---------------------------------------------------------------------------

# Prefijos de URL SQLAlchemy (solo motores SQL)
_DRIVER_MAP = {
    "postgresql": "postgresql+psycopg2",
    "mysql":      "mysql+pymysql",
    "mariadb":    "mysql+pymysql",   # MariaDB es compatible con el driver MySQL
    "mssql":      "mssql+pyodbc",
    "oracle":     "oracle+oracledb",
}

# Puerto default por motor
_DEFAULT_PORTS = {
    "postgresql": 5432,
    "mysql":      3306,
    "mariadb":    3306,
    "mssql":      1433,
    "oracle":     1521,
    "mongodb":    27017,
}

# Quoting de identificadores de tabla por motor
_QUOTE = {
    "postgresql": ('"',  '"'),
    "mysql":      ("`",  "`"),
    "mariadb":    ("`",  "`"),
    "mssql":      ("[",  "]"),
    "oracle":     ('"',  '"'),
    "sqlite":     ('"',  '"'),
    "mongodb":    ("",   ""),   # NoSQL, no aplica
}


# ---------------------------------------------------------------------------
# Motores SQL → SQLAlchemy Engine
# ---------------------------------------------------------------------------

def build_external_engine(config) -> sqlalchemy.engine.Engine:
    """
    Construye un SQLAlchemy Engine para una fuente de datos SQL externa.

    Soporta: postgresql, mysql, mariadb, mssql, oracle, sqlite.
    Para MongoDB usar build_mongodb_client().

    Args:
        config: ConnectionConfig con los parametros de conexion.

    Returns:
        sqlalchemy.engine.Engine listo para usarse.

    Raises:
        ValueError: engine_type no soportado o es mongodb (usar build_mongodb_client).
    """
    engine_type = config.engine_type

    if engine_type == "mongodb":
        raise ValueError(
            "MongoDB no usa SQLAlchemy. Usar build_mongodb_client(config) en su lugar."
        )

    if engine_type not in _DRIVER_MAP and engine_type != "sqlite":
        raise ValueError(f"engine_type no soportado: {engine_type}")

    url = _build_sql_url(config)

    logger.info(
        f"Construyendo engine {engine_type}: "
        f"{config.host or config.database}:{config.port or _DEFAULT_PORTS.get(engine_type, '')}"
    )

    return sqlalchemy.create_engine(
        url,
        pool_pre_ping=True,
        pool_size=2,
        max_overflow=0,
        pool_timeout=20,
    )


def _build_sql_url(config) -> str:
    """Construye la URL de conexion SQLAlchemy segun el motor."""
    engine_type = config.engine_type
    encoded = quote_plus(config.password) if config.password else ""

    if engine_type == "sqlite":
        return f"sqlite:///{config.database}"

    if engine_type == "oracle":
        port = config.port or _DEFAULT_PORTS["oracle"]
        # Preferir service_name (Oracle 12c+). Si no, usar database como SID.
        if config.service_name:
            return (
                f"oracle+oracledb://{config.username}:{encoded}"
                f"@{config.host}:{port}"
                f"/?service_name={config.service_name}"
            )
        return (
            f"oracle+oracledb://{config.username}:{encoded}"
            f"@{config.host}:{port}/{config.database}"
        )

    if engine_type == "mssql":
        port = config.port or _DEFAULT_PORTS["mssql"]
        return (
            f"mssql+pyodbc://{config.username}:{encoded}"
            f"@{config.host}:{port}/{config.database}"
            f"?driver=ODBC+Driver+17+for+SQL+Server"
        )

    # postgresql, mysql, mariadb
    driver = _DRIVER_MAP[engine_type]
    port = config.port or _DEFAULT_PORTS[engine_type]
    return f"{driver}://{config.username}:{encoded}@{config.host}:{port}/{config.database}"


# ---------------------------------------------------------------------------
# MongoDB → pymongo MongoClient
# ---------------------------------------------------------------------------

def build_mongodb_client(config):
    """
    Construye un pymongo.MongoClient para una fuente MongoDB.

    Soporta autenticacion opcional (sin credenciales = instancia local sin auth).

    Args:
        config: ConnectionConfig con engine_type='mongodb'.

    Returns:
        pymongo.MongoClient activo.

    Raises:
        ImportError: si pymongo no esta instalado.
    """
    try:
        from pymongo import MongoClient
    except ImportError:
        raise ImportError(
            "pymongo no esta instalado. Agregar 'pymongo>=4.0.0' a requirements.txt"
        )

    port = config.port or _DEFAULT_PORTS["mongodb"]

    if config.username and config.password:
        encoded = quote_plus(config.password)
        uri = (
            f"mongodb://{config.username}:{encoded}"
            f"@{config.host}:{port}/{config.database}"
        )
    else:
        uri = f"mongodb://{config.host}:{port}"

    logger.info(f"Construyendo cliente MongoDB: {config.host}:{port}/{config.database}")
    return MongoClient(uri, serverSelectionTimeoutMS=10_000)


# ---------------------------------------------------------------------------
# Helpers de referencia de tabla por motor
# ---------------------------------------------------------------------------

def get_source_table_ref(engine_type: str, schema: str, table: str) -> str:
    """
    Construye la referencia SQL a una tabla fuente con el quoting correcto.

    Ejemplos:
        postgresql  → "public"."users"
        mysql       → `mydb`.`orders`
        mariadb     → `mydb`.`orders`
        mssql       → [dbo].[users]
        oracle      → "HR"."EMPLOYEES"
        sqlite      → "users"
        mongodb     → "users"  (nombre de coleccion, el quoting no aplica en pymongo)

    Args:
        engine_type: tipo de motor.
        schema: schema/database fuente (puede ser vacio).
        table: nombre de la tabla o coleccion.

    Returns:
        String con la referencia calificada.
    """
    q_open, q_close = _QUOTE.get(engine_type, ('"', '"'))
    quoted_table = f"{q_open}{table}{q_close}" if q_open else table

    # MongoDB y SQLite no califican con schema
    if not schema or engine_type in ("sqlite", "mongodb"):
        return quoted_table

    quoted_schema = f"{q_open}{schema}{q_close}"
    return f"{quoted_schema}.{quoted_table}"
