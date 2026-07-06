"""
main.py — Entrypoint del Cloud Run Job
───────────────────────────────────────
Ejecuta en secuencia:
  1. Tracker de Spark (Fase 1) — recolecta OPEX y escribe en GCS.
  2. Token Engine (Fase 2)     — convierte OPEX a tokens en el ledger PG.

Este es el único proceso que corre en el contenedor. Cloud Scheduler
lo invoca cada 30 minutos.
"""

import logging
import sys
from datetime import datetime, timezone

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
log = logging.getLogger("main")


def main():
    log.info("══════════════════════════════════════════════")
    log.info("  GCP Token Platform — %s", datetime.now(timezone.utc).isoformat())
    log.info("══════════════════════════════════════════════")

    errors = []

    # ── Paso 1: Tracker ────────────────────────────────────────
    log.info("▶ Paso 1/2: Spark Cost Tracker")
    try:
        from fase1.tracker.gcp_cost_tracker import main as run_tracker
        run_tracker()
    except Exception as exc:
        log.exception("Error en el tracker: %s", exc)
        errors.append(("tracker", exc))

    # ── Paso 2: Token Engine ───────────────────────────────────
    log.info("▶ Paso 2/2: Token Engine")
    try:
        from fase2.engine.token_engine import main as run_engine
        run_engine()
    except Exception as exc:
        log.exception("Error en el token engine: %s", exc)
        errors.append(("token_engine", exc))

    # ── Resultado ──────────────────────────────────────────────
    if errors:
        for step, exc in errors:
            log.error("FALLO en %s: %s", step, exc)
        log.error("══ Ejecución con errores ══")
        sys.exit(1)
    else:
        log.info("══ Ejecución completada sin errores ══")


if __name__ == "__main__":
    main()
