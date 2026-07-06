"""Dispatcher central: valida operation_type y delega al servicio correspondiente.

Todas las operaciones entran por aqui. El Dispatcher construye los servicios
una vez y los reutiliza por instancia (vida util = request en Cloud Functions).
"""
import sqlalchemy
from pydantic import ValidationError

from app.dto.request_models import (
    BlooAuditRequest, ConnectRequest, DisconnectRequest,
    FieldTrackingRequest, FullScanRequest, GetRegistryRequest,
    ImportRequest, JobStatusRequest, ListSchemasRequest, ListTablesRequest,
    PreviewRequest, SnapshotRequest, UpdateStatusRequest,
)
from app.services.connection_service import ConnectionService
from app.services.exploration_service import ExplorationService
from app.services.ingestion_service import IngestionService
from app.services.metadata_service import MetadataService
from app.utils.logger import get_logger
from app.utils.secret_manager import SecretManagerClient
from settings import get_settings

logger = get_logger(__name__)

VALID_OPERATIONS = {
    "connect", "disconnect",
    "list_schemas", "list_tables", "preview", "full_scan",
    "snapshot", "field_tracking", "bloo_audit",
    "import", "job_status", "get_registry", "update_status",
}


class Dispatcher:

    def __init__(self, engine: sqlalchemy.engine.Engine) -> None:
        settings = get_settings()
        self._engine = engine
        secrets = SecretManagerClient(project_id=settings.gcp_project_id)
        self._conn = ConnectionService(catalog_schema=settings.catalog_schema, secret_client=secrets)
        self._explore = ExplorationService()
        self._meta = MetadataService(catalog_schema=settings.catalog_schema)
        self._ingest = IngestionService(
            catalog_schema=settings.catalog_schema,
            data_schema=settings.data_schema,
        )

    # ------------------------------------------------------------------
    # Entry point
    # ------------------------------------------------------------------

    def dispatch(self, payload: dict) -> tuple:
        op = payload.get("operation_type", "")
        if not op:
            return {"status": "error", "message": "El campo 'operation_type' es requerido"}, 400
        if op not in VALID_OPERATIONS:
            return {
                "status": "error",
                "message": f"operation_type '{op}' no válido. Opciones: {sorted(VALID_OPERATIONS)}",
            }, 400

        tenant_id: str = payload.get("tenant_id", "default")

        try:
            return self._route(op, payload, tenant_id)
        except ConnectionError as exc:
            return {"status": "error", "message": str(exc)}, 500
        except ValueError as exc:
            return {"status": "error", "message": str(exc)}, 400
        except Exception:
            logger.exception(f"Error inesperado en '{op}'")
            return {"status": "error", "message": "Error interno del servidor"}, 500

    # ------------------------------------------------------------------
    # Router
    # ------------------------------------------------------------------

    def _route(self, op: str, payload: dict, tenant_id: str) -> tuple:
        if op == "connect":
            return self._connect(payload, tenant_id)
        if op == "disconnect":
            return self._disconnect(payload, tenant_id)
        if op == "list_schemas":
            return self._list_schemas(payload, tenant_id)
        if op == "list_tables":
            return self._list_tables(payload, tenant_id)
        if op == "preview":
            return self._preview(payload, tenant_id)
        if op == "full_scan":
            return self._full_scan(payload, tenant_id)
        if op == "snapshot":
            return self._snapshot(payload, tenant_id)
        if op == "field_tracking":
            return self._field_tracking(payload, tenant_id)
        if op == "bloo_audit":
            return self._bloo_audit(payload, tenant_id)
        if op == "import":
            return self._import(payload, tenant_id)
        if op == "job_status":
            return self._job_status(payload, tenant_id)
        if op == "get_registry":
            return self._get_registry(tenant_id)
        if op == "update_status":
            return self._update_status(payload, tenant_id)

    # ------------------------------------------------------------------
    # Connection layer
    # ------------------------------------------------------------------

    def _connect(self, payload, tenant_id: str) -> tuple:
        try:
            req = ConnectRequest(**payload)
        except ValidationError as exc:
            return _val_error(exc)
        result = self._conn.connect(self._engine, req.source, tenant_id)
        return {"status": "success", **result}, 201

    def _disconnect(self, payload, tenant_id: str) -> tuple:
        try:
            req = DisconnectRequest(**payload)
        except ValidationError as exc:
            return _val_error(exc)
        config = self._conn.resolve(self._engine, req.connection_id, tenant_id)
        if config is None:
            return _expired(req.connection_id)
        self._conn.disconnect(self._engine, req.connection_id, tenant_id)
        return {"status": "success", "message": "Conexión eliminada"}, 200

    # ------------------------------------------------------------------
    # Exploration layer
    # ------------------------------------------------------------------

    def _list_schemas(self, payload, tenant_id: str) -> tuple:
        try:
            req = ListSchemasRequest(**payload)
        except ValidationError as exc:
            return _val_error(exc)
        config = self._resolve(req.connection_id, tenant_id)
        if isinstance(config, tuple):
            return config
        schemas = self._explore.list_schemas(config)
        return {"status": "success", "schemas": schemas, "total": len(schemas)}, 200

    def _list_tables(self, payload, tenant_id: str) -> tuple:
        try:
            req = ListTablesRequest(**payload)
        except ValidationError as exc:
            return _val_error(exc)
        config = self._resolve(req.connection_id, tenant_id)
        if isinstance(config, tuple):
            return config
        tables = self._explore.list_tables(config, req.schema_name)
        return {"status": "success", "schema_name": req.schema_name, "tables": tables, "total": len(tables)}, 200

    def _preview(self, payload, tenant_id: str) -> tuple:
        try:
            req = PreviewRequest(**payload)
        except ValidationError as exc:
            return _val_error(exc)
        config = self._resolve(req.connection_id, tenant_id)
        if isinstance(config, tuple):
            return config
        result = self._explore.preview(config, req.schema_name, req.table_name, req.limit)
        return {"status": "success", **result}, 200

    def _full_scan(self, payload, tenant_id: str) -> tuple:
        try:
            req = FullScanRequest(**payload)
        except ValidationError as exc:
            return _val_error(exc)
        config = self._resolve(req.connection_id, tenant_id)
        if isinstance(config, tuple):
            return config
        result = self._explore.full_scan(config, req.schema_name, req.table_name)
        return {"status": "success", **result}, 200

    # ------------------------------------------------------------------
    # Metadata layer
    # ------------------------------------------------------------------

    def _snapshot(self, payload, tenant_id: str) -> tuple:
        try:
            req = SnapshotRequest(**payload)
        except ValidationError as exc:
            return _val_error(exc)
        config = self._resolve(req.connection_id, tenant_id)
        if isinstance(config, tuple):
            return config
        result = self._meta.snapshot(config, self._engine, req.schema_name, tenant_id)
        return {"status": "success", **result}, 200

    def _field_tracking(self, payload, tenant_id: str) -> tuple:
        try:
            req = FieldTrackingRequest(**payload)
        except ValidationError as exc:
            return _val_error(exc)
        config = self._resolve(req.connection_id, tenant_id)
        if isinstance(config, tuple):
            return config
        result = self._meta.field_tracking(config, self._engine, req.schema_name, req.table_name, tenant_id)
        return {"status": "success", **result}, 200

    def _bloo_audit(self, payload, tenant_id: str) -> tuple:
        try:
            req = BlooAuditRequest(**payload)
        except ValidationError as exc:
            return _val_error(exc)
        config = self._resolve(req.connection_id, tenant_id)
        if isinstance(config, tuple):
            return config
        result = self._meta.bloo_audit(config, req.schema_name)
        return {"status": "success", **result}, 200

    # ------------------------------------------------------------------
    # Ingestion layer
    # ------------------------------------------------------------------

    def _import(self, payload, tenant_id: str) -> tuple:
        try:
            req = ImportRequest(**payload)
        except ValidationError as exc:
            return _val_error(exc)
        config = self._resolve(req.connection_id, tenant_id)
        if isinstance(config, tuple):
            return config

        target = req.target_table or f"{req.source_table}_{config.engine_type}_imported"
        result = self._ingest.create_import_job(
            self._engine, config, req.schema_name, req.source_table, target, req.if_exists, tenant_id
        )

        if result.get("_skipped"):
            return {
                "status": "skipped",
                "message": f"'{req.source_table}' ya fue importada. Usa if_exists: 'overwrite' para reimportar.",
                "registry": result["registry"],
            }, 409

        return {"status": "accepted", **result}, 202

    def _job_status(self, payload, tenant_id: str) -> tuple:
        try:
            req = JobStatusRequest(**payload)
        except ValidationError as exc:
            return _val_error(exc)
        job = self._ingest.job_status(self._engine, req.job_id, tenant_id)
        if not job:
            return {"status": "error", "message": f"job_id '{req.job_id}' no encontrado"}, 404
        return {"status": "success", "job": job}, 200

    def _get_registry(self, tenant_id: str) -> tuple:
        entries = self._ingest.get_registry(self._engine, tenant_id)
        return {"status": "success", "total": len(entries), "registry": entries}, 200

    def _update_status(self, payload, tenant_id: str) -> tuple:
        try:
            req = UpdateStatusRequest(**payload)
        except ValidationError as exc:
            return _val_error(exc)
        updated = self._ingest.update_status(self._engine, req.target_table, req.status, tenant_id)
        if not updated:
            return {"status": "error", "message": f"Tabla '{req.target_table}' no encontrada"}, 404
        return {
            "status": "success",
            "message": f"Estado de '{req.target_table}' actualizado a '{req.status}'",
        }, 200

    # ------------------------------------------------------------------
    # Helper: resolve connection_id
    # ------------------------------------------------------------------

    def _resolve(self, connection_id: str, tenant_id: str):
        """Returns ConnectionConfig or a (response, status_code) error tuple."""
        config = self._conn.resolve(self._engine, connection_id, tenant_id)
        if config is None:
            return _expired(connection_id)
        return config


# ---------------------------------------------------------------------------
# Response helpers
# ---------------------------------------------------------------------------

def _val_error(exc: ValidationError) -> tuple:
    msgs = [f"{e['loc'][0] if e['loc'] else 'campo'}: {e['msg']}" for e in exc.errors()]
    return {"status": "error", "message": "; ".join(msgs)}, 422


def _expired(connection_id: str) -> tuple:
    return {
        "status": "error",
        "message": f"connection_id '{connection_id}' no encontrado o expirado (TTL 4h)",
    }, 410
