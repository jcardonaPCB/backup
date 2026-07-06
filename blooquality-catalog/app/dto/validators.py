"""Validadores compartidos para identificadores PostgreSQL."""
import re

_IDENTIFIER_RE = re.compile(r'^[a-zA-Z_][a-zA-Z0-9_]*$')
_MAX_ID_LEN = 63


def pg_id(value: str, field: str) -> str:
    """Validates a safe PostgreSQL identifier (alphanumeric + underscore, starts with letter/_)."""
    v = (value or "").strip()
    if not v:
        raise ValueError(f"{field} no puede estar vacio")
    if not _IDENTIFIER_RE.match(v):
        raise ValueError(f"{field}: solo letras, numeros y guion bajo, iniciando con letra o guion bajo")
    if len(v) > _MAX_ID_LEN:
        raise ValueError(f"{field}: maximo {_MAX_ID_LEN} caracteres")
    return v
