"""
Logica de rastreo y deteccion de cambios en campos de tablas PostgreSQL.

Compara el estado actual de columnas (information_schema) contra el snapshot
almacenado en la tabla de catalogo y registra los cambios detectados.
"""
from dataclasses import dataclass
from enum import Enum
from typing import Dict, List, Any

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.utils.logger import get_logger

logger = get_logger(__name__)


class ChangeType(str, Enum):
    ADDED = "ADDED"
    REMOVED = "REMOVED"
    TYPE_CHANGED = "TYPE_CHANGED"
    NO_CHANGE = "NO_CHANGE"


@dataclass
class FieldChange:
    table_name: str
    column_name: str
    old_type: str = None
    new_type: str = None
    change_type: ChangeType = ChangeType.NO_CHANGE
    detected_at: str = None
    schema_name: str = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "table_name": self.table_name,
            "column_name": self.column_name,
            "old_type": self.old_type,
            "new_type": self.new_type,
            "change_type": self.change_type.value,
            "detected_at": self.detected_at,
            "schema_name": self.schema_name,
        }


class FieldTracker:
    """
    Rastreador de cambios en campos de tablas PostgreSQL.

    Args:
        catalog_schema: Schema donde se almacenan las tablas de catalogo
                        (field_snapshots, catalog_changes). Default: 'bq_catalog'.
    """

    def __init__(self, catalog_schema: str = "bq_catalog") -> None:
        self.catalog_schema = catalog_schema

    def get_current_fields(
        self, conn: Connection, schema: str, table: str
    ) -> Dict[str, str]:
        """
        Obtiene el estado actual de columnas de una tabla desde information_schema.

        Returns:
            Dict {column_name: data_type} ordenado por posicion.
        """
        result = conn.execute(
            text(
                "SELECT column_name, data_type "
                "FROM information_schema.columns "
                "WHERE table_schema = :schema AND table_name = :table "
                "ORDER BY ordinal_position"
            ),
            {"schema": schema, "table": table},
        )
        return {row[0]: row[1] for row in result.fetchall()}

    def detect_changes(
        self,
        table_name: str,
        schema_name: str,
        current_fields: Dict[str, str],
        previous_fields: Dict[str, str],
    ) -> List[FieldChange]:
        """
        Compara estado actual vs snapshot anterior y produce una lista de cambios.

        Detecta:
          - ADDED:        Campo nuevo en current que no existia en previous.
          - REMOVED:      Campo que existia en previous y ya no esta en current.
          - TYPE_CHANGED: Campo presente en ambos pero con tipo de dato diferente.

        Returns:
            Lista de FieldChange. Vacia si no hay diferencias.
        """
        changes: List[FieldChange] = []
        current_names = set(current_fields.keys())
        previous_names = set(previous_fields.keys())

        for field in current_names - previous_names:
            changes.append(
                FieldChange(
                    table_name=table_name,
                    column_name=field,
                    new_type=current_fields[field],
                    change_type=ChangeType.ADDED,
                    schema_name=schema_name,
                )
            )

        for field in previous_names - current_names:
            changes.append(
                FieldChange(
                    table_name=table_name,
                    column_name=field,
                    old_type=previous_fields[field],
                    change_type=ChangeType.REMOVED,
                    schema_name=schema_name,
                )
            )

        for field in current_names & previous_names:
            if current_fields[field] != previous_fields[field]:
                changes.append(
                    FieldChange(
                        table_name=table_name,
                        column_name=field,
                        old_type=previous_fields[field],
                        new_type=current_fields[field],
                        change_type=ChangeType.TYPE_CHANGED,
                        schema_name=schema_name,
                    )
                )

        if changes:
            logger.info(
                f"Cambios detectados en {schema_name}.{table_name}",
                extra={"extra_data": {"cambios": len(changes)}},
            )

        return changes

    def save_changes_postgres(
        self, conn: Connection, changes: List[FieldChange]
    ) -> None:
        """
        Persiste los cambios detectados en la tabla de auditoria del catalogo.

        No hace nada si la lista de cambios esta vacia.
        """
        if not changes:
            return

        insert_query = text(
            f"INSERT INTO {self.catalog_schema}.catalog_changes "
            f"(table_name, column_name, old_type, new_type, change_type, detected_at, schema_name) "
            f"VALUES (:table_name, :column_name, :old_type, :new_type, :change_type, NOW(), :schema_name)"
        )

        for change in changes:
            conn.execute(insert_query, change.to_dict())

        logger.info(f"Persistidos {len(changes)} cambios en {self.catalog_schema}.catalog_changes")
