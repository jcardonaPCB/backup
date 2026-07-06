"""
fase2/engine/token_engine.py
─────────────────────────────
Motor de tokens: convierte OPEX real (CSV del tracker) en transacciones
del ledger de PostgreSQL.

Responsabilidades:
  1. Leer el CSV de GCS buscando filas donde ledger_written=False.
  2. Para cada fila:
       a. Verificar que el tenant existe en la tabla tenants.
       b. Calcular tokens = opex_usd / token_value_usd.
       c. Escribir una fila en token_transactions (debit_job).
       d. Marcar ledger_written=True en el CSV.
  3. Refrescar la vista materializada tenant_monthly_balance.

Garantías:
  • Idempotente: usa job_selector como clave de unicidad en el ledger.
    Si el mismo selector se procesa dos veces, la segunda escritura
    se ignora (ON CONFLICT DO NOTHING).
  • Transaccional: si falla la escritura en PG, no se actualiza el CSV.

Ejecutar:
  python -m fase2.engine.token_engine
"""

import io
import logging
from datetime import datetime, timezone, date

import pandas as pd
from google.cloud import storage

from shared.config import cfg
from shared.db import get_conn, get_dict_cursor

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)

storage_client = storage.Client()


# ─────────────────────────────────────────────────────────────
# GCS helpers
# ─────────────────────────────────────────────────────────────

def load_csv_from_gcs() -> pd.DataFrame:
    blob = storage_client.bucket(cfg.gcs_bucket).blob(cfg.gcs_spark_csv_key)
    if not blob.exists():
        log.info("CSV no encontrado en GCS. Nada que procesar.")
        return pd.DataFrame()
    df = pd.read_csv(io.BytesIO(blob.download_as_bytes()))
    # Asegurar columna ledger_written (por compatibilidad con CSVs anteriores)
    if "ledger_written" not in df.columns:
        df["ledger_written"] = False
    return df


def save_csv_to_gcs(df: pd.DataFrame) -> None:
    buf = io.StringIO()
    df.to_csv(buf, index=False)
    storage_client.bucket(cfg.gcs_bucket).blob(cfg.gcs_spark_csv_key).upload_from_string(
        buf.getvalue(), content_type="text/csv"
    )
    log.info("CSV actualizado en GCS (%d filas).", len(df))


# ─────────────────────────────────────────────────────────────
# Validaciones de base de datos
# ─────────────────────────────────────────────────────────────

def get_known_tenants() -> set[str]:
    """Retorna el conjunto de tenant IDs registrados en la DB."""
    with get_dict_cursor() as cur:
        cur.execute("SELECT id FROM tenants WHERE is_active = TRUE")
        return {row["id"] for row in cur.fetchall()}


def get_active_subscription(tenant_id: str) -> dict | None:
    """Retorna la suscripción activa del tenant, o None si no tiene."""
    with get_dict_cursor() as cur:
        cur.execute(
            """
            SELECT s.id, s.plan_id, p.tokens_per_month, p.token_value_usd_override
            FROM subscriptions s
            JOIN plans p ON p.id = s.plan_id
            WHERE s.tenant_id = %s AND s.status = 'active'
            LIMIT 1
            """,
            (tenant_id,),
        )
        row = cur.fetchone()
        return dict(row) if row else None


# ─────────────────────────────────────────────────────────────
# Escritura en el ledger
# ─────────────────────────────────────────────────────────────

def write_debit_job(row: pd.Series, subscription_id: str | None) -> bool:
    """
    Escribe una transacción debit_job en el ledger.
    Retorna True si se insertó, False si ya existía (idempotencia).

    La cantidad de tokens es negativa (débito).
    """
    opex_usd    = float(row.get("opex_usd", 0) or 0)
    token_value = cfg.token_value_usd  # valor canónico del momento
    tokens      = -(opex_usd / token_value) if opex_usd > 0 else 0.0

    # Mes de consumo: usar end_time del job
    end_time_str = str(row.get("end_time", ""))
    try:
        end_dt   = datetime.fromisoformat(end_time_str.replace("Z", "+00:00"))
        period   = date(end_dt.year, end_dt.month, 1)
    except (ValueError, TypeError):
        period = date.today().replace(day=1)

    sql = """
        INSERT INTO token_transactions (
            tenant_id, type, tokens, usd_equivalent,
            job_selector, job_type, job_name, driver_pod,
            duration_sec, cpu_total_s, mem_total_gb_s,
            period_month, subscription_id, token_value_usd
        ) VALUES (
            %(tenant_id)s, 'debit_job', %(tokens)s, %(usd_equivalent)s,
            %(job_selector)s, %(job_type)s, %(job_name)s, %(driver_pod)s,
            %(duration_sec)s, %(cpu_total_s)s, %(mem_total_gb_s)s,
            %(period_month)s, %(subscription_id)s, %(token_value_usd)s
        )
        ON CONFLICT (job_selector) DO NOTHING
        RETURNING id
    """
    # Nota: el ON CONFLICT requiere un UNIQUE INDEX en job_selector para debit_job.
    # Ver migración V2 si no lo tiene aún.

    params = {
        "tenant_id":       str(row.get("tenant_id", "")),
        "tokens":          round(tokens, 4),
        "usd_equivalent":  round(opex_usd, 8),
        "job_selector":    str(row.get("selector", "")),
        "job_type":        str(row.get("job_type", "unknown")),
        "job_name":        str(row.get("job_name", "")) or None,
        "driver_pod":      str(row.get("driver_pod", "")) or None,
        "duration_sec":    float(row.get("duration_sec", 0) or 0),
        "cpu_total_s":     float(row.get("cpu_total_s", 0) or 0),
        "mem_total_gb_s":  float(row.get("mem_total_gb_s", 0) or 0),
        "period_month":    period,
        "subscription_id": subscription_id,
        "token_value_usd": round(token_value, 6),
    }

    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            inserted = cur.fetchone() is not None

    if inserted:
        log.info(
            "  Ledger: debit_job tenant=%s selector=%s tokens=%.4f opex=$%.6f",
            params["tenant_id"], params["job_selector"],
            abs(params["tokens"]), params["usd_equivalent"]
        )
    else:
        log.info(
            "  Ya existía en ledger: selector=%s (idempotente).",
            params["job_selector"]
        )

    return inserted


def refresh_balances() -> None:
    """Refresca la vista materializada de saldos."""
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT refresh_balances()")
    log.info("Vista tenant_monthly_balance refrescada.")


# ─────────────────────────────────────────────────────────────
# Main
# ─────────────────────────────────────────────────────────────

def main() -> None:
    now = datetime.now(timezone.utc)
    log.info("════ Token Engine — %s ════", now.isoformat())

    df = load_csv_from_gcs()
    if df.empty:
        log.info("CSV vacío. Nada que procesar.")
        return

    # Solo filas pendientes
    pending = df[df["ledger_written"] == False].copy()  # noqa: E712
    log.info("Filas pendientes de procesar: %d / %d", len(pending), len(df))

    if pending.empty:
        log.info("Todas las filas ya fueron escritas al ledger.")
        return

    known_tenants = get_known_tenants()
    log.info("Tenants registrados en DB: %d", len(known_tenants))

    n_written    = 0
    n_skipped    = 0
    n_idempotent = 0
    updated_indices: list[int] = []

    for idx, row in pending.iterrows():
        tenant_id = str(row.get("tenant_id", "")).strip()

        if not tenant_id:
            log.warning("  Fila %d sin tenant_id — omitida (job huérfano).", idx)
            n_skipped += 1
            continue

        if tenant_id not in known_tenants:
            log.warning(
                "  Fila %d: tenant '%s' no registrado en DB — omitida. "
                "Registrar el tenant primero.",
                idx, tenant_id
            )
            n_skipped += 1
            continue

        # Obtener subscription_id para trazabilidad (opcional)
        sub = get_active_subscription(tenant_id)
        sub_id = sub["id"] if sub else None

        try:
            inserted = write_debit_job(row, sub_id)
            if inserted:
                n_written += 1
            else:
                n_idempotent += 1
            # Marcar como escrito independientemente (ya existía o se insertó)
            updated_indices.append(idx)
        except Exception as exc:
            log.error("  Error procesando fila %d (selector=%s): %s", idx, row.get("selector"), exc)
            # No marcamos como escrito; se reintentará en la próxima ejecución
            n_skipped += 1

    # Actualizar CSV en GCS solo si hubo cambios
    if updated_indices:
        df.loc[updated_indices, "ledger_written"] = True
        save_csv_to_gcs(df)
        log.info(
            "Resumen: %d escritos, %d idempotentes, %d omitidos.",
            n_written, n_idempotent, n_skipped
        )

    # Refrescar vista materializada si hubo inserciones nuevas
    if n_written > 0:
        refresh_balances()

    log.info("════ Token Engine completado ════")


if __name__ == "__main__":
    main()
