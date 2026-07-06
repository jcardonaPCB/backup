#!/usr/bin/env python3
"""
Pre-chequeo de conexión a la base de datos SIN Spark.
Corre en < 3 segundos y falla rápido antes de arrancar la JVM.

Uso:
    python scripts/check_db.py --tenant bloodev-proci
    python scripts/check_db.py --tenant bloodev-proci --timeout 5

Exit codes:
    0 — conexión OK
    1 — error de conexión (etcd, red, credenciales, SSL)
"""

import argparse
import os
import sys
from pathlib import Path

# Asegurar que la raíz del proyecto esté en el path
sys.path.insert(0, str(Path(__file__).parent.parent))

from dotenv import load_dotenv
load_dotenv()


def _classify_error(exc: Exception) -> str:
    """Devuelve un mensaje accionable según el tipo de error."""
    msg = str(exc).lower()

    if "pg_hba.conf" in msg or "no encryption" in msg:
        return (
            "BD rechaza la conexion sin SSL.\n"
            "  Causa: pg_hba.conf requiere conexion cifrada.\n"
            "  Estado: sslmode=require ya aplicado en profiling.py (fix anterior).\n"
            "  Accion: verifica que el servidor PostgreSQL acepte SSL en el puerto 5432."
        )
    if "password authentication failed" in msg or "authentication failed" in msg:
        return (
            "Credenciales incorrectas.\n"
            "  Accion: actualiza usuario/password en etcd con etcd_put.py."
        )
    if "connection refused" in msg or "could not connect" in msg:
        return (
            "No se puede alcanzar el servidor.\n"
            "  Accion: verifica host/puerto en etcd y que el firewall permita la IP de esta maquina."
        )
    if "timeout" in msg or "timed out" in msg:
        return (
            "Timeout de conexion.\n"
            "  Accion: verifica que el host sea alcanzable (ping / telnet) y que el puerto 5432 este abierto."
        )
    if "ssl" in msg or "certificate" in msg:
        return (
            "Error SSL/TLS.\n"
            "  Accion: verifica que el servidor tiene un certificado valido o usa sslmode=require."
        )
    if "etcd" in msg or "connectionfailed" in msg or "failed to connect" in msg:
        return (
            "No se pudo conectar a etcd.\n"
            "  Accion: verifica ETCD_HOST y ETCD_PORT en .env y que etcd este corriendo."
        )
    if "no value in etcd" in msg or "bad config" in msg:
        return (
            "Clave de tenant no encontrada en etcd.\n"
            "  Accion: ejecuta etcd_put.py para registrar la config del tenant."
        )
    return f"Error inesperado: {exc}"


def check(tenant: str, timeout: int) -> int:
    # 1. Leer credenciales desde etcd
    try:
        from app.config.settings import AppSettings
        from app.service.etcd_service import EtcdService

        settings = AppSettings()
        etcd = EtcdService(settings)
        db_config = etcd.get_db_config(tenant)
    except Exception as exc:
        print(f"[CHECK-DB] ETCD ERROR: {_classify_error(exc)}", file=sys.stderr)
        return 1

    host = db_config.host
    port = db_config.port
    name = db_config.name

    # 2. Probar conexión con pg8000 (sin Spark, sin JVM)
    try:
        import pg8000.native

        if db_config.user is None or db_config.password is None:
            iam_user = os.environ.get("DB_IAM_USER")
            if not iam_user:
                print(
                    "[CHECK-DB] ERROR: Credenciales IAM (DB_IAM_USER) no definidas.",
                    file=sys.stderr,
                )
                return 1
            conn = pg8000.native.Connection(
                host=host,
                database=name,
                user=iam_user,
                timeout=timeout,
                ssl_context=False,
            )
        else:
            import ssl
            ssl_ctx = ssl.create_default_context()
            ssl_ctx.check_hostname = False
            ssl_ctx.verify_mode = ssl.CERT_NONE
            conn = pg8000.native.Connection(
                host=host,
                port=port,
                database=name,
                user=db_config.user,
                password=db_config.password,
                timeout=timeout,
                ssl_context=ssl_ctx,
            )

        conn.run("SELECT 1")
        conn.close()
        print(f"[CHECK-DB] OK  {host}:{port}/{name}  (tenant={tenant})")
        return 0

    except Exception as exc:
        print(f"[CHECK-DB] FAIL  {host}:{port}/{name}", file=sys.stderr)
        print(f"[CHECK-DB] {_classify_error(exc)}", file=sys.stderr)
        return 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Pre-chequeo de conexion a BD")
    parser.add_argument("--tenant",  required=True, help="Tenant etcd (ej: bloodev-proci)")
    parser.add_argument("--timeout", type=int, default=8, help="Timeout TCP en segundos (default: 8)")
    args = parser.parse_args()
    return check(args.tenant, args.timeout)


if __name__ == "__main__":
    sys.exit(main())
