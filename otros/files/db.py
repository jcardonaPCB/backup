"""
shared/db.py
────────────
Pool de conexiones PostgreSQL compartido.
Usa psycopg2 con un pool simple. En Cloud Run Jobs (ejecución corta)
un pool de 1-3 conexiones es suficiente.
"""

import logging
from contextlib import contextmanager
from typing import Generator

import psycopg2
from psycopg2 import pool as pg_pool
from psycopg2.extras import RealDictCursor

from shared.config import cfg

log = logging.getLogger(__name__)

_pool: pg_pool.SimpleConnectionPool | None = None


def _get_pool() -> pg_pool.SimpleConnectionPool:
    global _pool
    if _pool is None:
        log.info("Inicializando pool de conexiones PostgreSQL...")
        _pool = pg_pool.SimpleConnectionPool(
            minconn=1,
            maxconn=3,
            host=cfg.db_host,
            port=cfg.db_port,
            dbname=cfg.db_name,
            user=cfg.db_user,
            password=cfg.db_password,
            connect_timeout=10,
            options="-c statement_timeout=30000",  # 30s max por query
        )
        log.info("Pool listo.")
    return _pool


@contextmanager
def get_conn() -> Generator:
    """
    Context manager que entrega una conexión del pool y la devuelve al salir.
    Hace rollback automático si hay excepción.

    Uso:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT ...")
    """
    p = _get_pool()
    conn = p.getconn()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        p.putconn(conn)


@contextmanager
def get_dict_cursor():
    """
    Context manager que entrega un cursor con resultados como dicts.

    Uso:
        with get_dict_cursor() as cur:
            cur.execute("SELECT * FROM tenants")
            rows = cur.fetchall()  # lista de dicts
    """
    with get_conn() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            yield cur


def close_pool() -> None:
    global _pool
    if _pool:
        _pool.closeall()
        _pool = None
        log.info("Pool de conexiones cerrado.")
