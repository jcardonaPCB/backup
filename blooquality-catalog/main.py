"""Endpoint HTTP principal de blooquality-catalog.

Todas las operaciones entran por POST / con un cuerpo JSON que contiene
el campo 'operation_type'. El Dispatcher valida y delega al servicio correcto.

Operaciones disponibles:
  Conexion:    connect, disconnect
  Exploración: list_schemas, list_tables, preview, full_scan
  Metadata:    snapshot, field_tracking, bloo_audit
  Ingesta:     import, job_status, get_registry, update_status

Seguridad:
  - API Key via header 'X-API-Key'
  - Credenciales de fuentes externas almacenadas en GCP Secret Manager
  - Inputs validados con Pydantic antes de cualquier acceso a la DB
"""
import logging

import functions_framework
import sqlalchemy

from app.api.dispatcher import Dispatcher
from app.utils.logger import get_logger
from settings import get_settings

logger = get_logger(__name__)
logging.basicConfig(level=logging.INFO)

CORS_HEADERS = {
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Methods": "POST, OPTIONS",
    "Access-Control-Allow-Headers": "Content-Type, X-API-Key",
}


def _build_engine() -> sqlalchemy.engine.Engine:
    settings = get_settings()
    return sqlalchemy.create_engine(
        "postgresql+pg8000://",
        creator=settings.get_db_creator(),
        pool_size=5,
        max_overflow=2,
        pool_timeout=30,
        pool_recycle=1800,
    )


def _authenticate(request) -> tuple:
    settings = get_settings()
    if not settings.api_key:
        logger.warning("API Key no configurada: autenticacion deshabilitada (modo dev)")
        return True, None

    provided = request.headers.get("X-API-Key", "")
    if not provided:
        return False, ({"status": "error", "message": "Header X-API-Key requerido"}, 401)
    if provided != settings.api_key:
        logger.warning("Intento de acceso con API Key invalida")
        return False, ({"status": "error", "message": "API Key invalida"}, 403)

    return True, None


@functions_framework.http
def blooquality_catalog(request):
    if request.method == "OPTIONS":
        return ("", 204, CORS_HEADERS)

    authenticated, auth_error = _authenticate(request)
    if not authenticated:
        body, code = auth_error
        return (body, code, CORS_HEADERS)

    payload = request.get_json(silent=True)
    if not payload:
        return ({"status": "error", "message": "Cuerpo vacio o Content-Type invalido"}, 400, CORS_HEADERS)

    logger.info("Request recibido", extra={"extra_data": {"operation_type": payload.get("operation_type")}})

    try:
        engine = _build_engine()
    except Exception:
        logger.exception("Error al construir el engine de base de datos")
        return ({"status": "error", "message": "Error de configuracion del servidor"}, 500, CORS_HEADERS)

    result = Dispatcher(engine).dispatch(payload)
    if isinstance(result, tuple):
        return (*result, CORS_HEADERS)
    return (result, 200, CORS_HEADERS)
