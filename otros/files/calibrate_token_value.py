"""
fase1/calibration/calibrate_token_value.py
───────────────────────────────────────────
Script de calibración del valor de un token.

Lee el historial de OPEX del CSV en GCS y calcula el valor óptimo
de 1 token en USD, basado en:
  1. Costo promedio real de los jobs por tipo.
  2. El "precio objetivo" que quieres cobrar por tipo de job.
  3. La cantidad de tokens que quieres que consuma cada tipo.

Salida: tabla de calibración + valor recomendado de TOKEN_VALUE_USD.
Ejecutar mensualmente o después de cambios de infraestructura.

Uso:
    python -m fase1.calibration.calibrate_token_value \\
        --target-margin 0.30 \\
        --anchor-job-type etl \\
        --anchor-tokens 5

    --target-margin:   Margen bruto deseado sobre el OPEX real (0.30 = 30%).
    --anchor-job-type: Tipo de job que debe consumir exactamente N tokens.
    --anchor-tokens:   Cuántos tokens debe consumir el job ancla en promedio.
"""

import argparse
import io
import logging

import pandas as pd
from google.cloud import storage

from shared.config import cfg

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)

storage_client = storage.Client()


def load_history() -> pd.DataFrame:
    blob = storage_client.bucket(cfg.gcs_bucket).blob(cfg.gcs_spark_csv_key)
    if not blob.exists():
        raise FileNotFoundError(
            f"No se encontró el CSV en gs://{cfg.gcs_bucket}/{cfg.gcs_spark_csv_key}. "
            "El tracker debe haber corrido al menos una vez."
        )
    df = pd.read_csv(io.BytesIO(blob.download_as_bytes()))
    df["end_time"] = pd.to_datetime(df["end_time"], utc=True)
    return df


def compute_calibration(
    df: pd.DataFrame,
    target_margin: float,
    anchor_job_type: str,
    anchor_tokens: int,
) -> dict:
    """
    Calcula el valor de token usando el método del job ancla:

    1. Toma el costo promedio real del job_type ancla (OPEX promedio).
    2. El precio de venta objetivo = OPEX * (1 + margen).
    3. Si ese job debe consumir `anchor_tokens` tokens,
       entonces 1 token = precio_venta / anchor_tokens.

    Luego aplica ese valor de token a todos los demás job_types
    para mostrar cuántos tokens consumirían en promedio.
    """
    required_cols = {"job_type", "opex_usd", "duration_sec"}
    missing = required_cols - set(df.columns)
    if missing:
        raise ValueError(f"Columnas faltantes en el CSV: {missing}. ¿Corriste la versión actualizada del tracker?")

    df = df[df["opex_usd"] > 0].copy()

    if anchor_job_type not in df["job_type"].values:
        available = sorted(df["job_type"].unique())
        raise ValueError(
            f"job_type ancla '{anchor_job_type}' no encontrado en el historial. "
            f"Disponibles: {available}"
        )

    # Estadísticas por tipo de job
    stats = (
        df.groupby("job_type")
        .agg(
            n_jobs=("opex_usd", "count"),
            opex_mean=("opex_usd", "mean"),
            opex_p50=("opex_usd", "median"),
            opex_p75=("opex_usd", lambda x: x.quantile(0.75)),
            opex_p95=("opex_usd", lambda x: x.quantile(0.95)),
            duration_mean_s=("duration_sec", "mean"),
        )
        .reset_index()
    )

    # Calcular token_value_usd desde el job ancla
    anchor_row    = stats[stats["job_type"] == anchor_job_type].iloc[0]
    anchor_opex   = anchor_row["opex_p50"]  # usamos p50 (mediana) — más robusto que media
    target_price  = anchor_opex * (1 + target_margin)
    token_value   = target_price / anchor_tokens

    # Aplicar a todos los job_types
    stats["tokens_avg"]  = (stats["opex_p50"] * (1 + target_margin) / token_value).round(2)
    stats["tokens_p75"]  = (stats["opex_p75"] * (1 + target_margin) / token_value).round(2)
    stats["tokens_p95"]  = (stats["opex_p95"] * (1 + target_margin) / token_value).round(2)
    stats["price_usd"]   = (stats["tokens_avg"] * token_value).round(6)
    stats["margin_usd"]  = (stats["price_usd"] - stats["opex_p50"]).round(6)

    return {
        "token_value_usd":  round(token_value, 6),
        "anchor_job_type":  anchor_job_type,
        "anchor_opex_p50":  round(float(anchor_opex), 6),
        "anchor_tokens":    anchor_tokens,
        "target_margin":    target_margin,
        "stats":            stats,
    }


def print_report(result: dict, df: pd.DataFrame) -> None:
    stats = result["stats"]

    print("\n" + "═" * 70)
    print("  CALIBRACIÓN DE TOKEN VALUE")
    print("═" * 70)
    print(f"  Historial: {len(df)} jobs | "
          f"período: {df['end_time'].min().date()} → {df['end_time'].max().date()}")
    print(f"  Job ancla:    {result['anchor_job_type']!r} "
          f"(OPEX p50 = ${result['anchor_opex_p50']:.6f})")
    print(f"  Tokens ancla: {result['anchor_tokens']} tokens por job promedio")
    print(f"  Margen:       {result['target_margin']*100:.0f}%")
    print()
    print(f"  ▶  TOKEN_VALUE_USD recomendado = ${result['token_value_usd']:.6f}")
    print("═" * 70)

    print("\n  Consumo estimado por tipo de job:\n")
    print(f"  {'job_type':<14} {'jobs':>5} {'OPEX p50':>10} {'tokens avg':>11} "
          f"{'tokens p75':>11} {'tokens p95':>11} {'precio USD':>11}")
    print("  " + "─" * 68)
    for _, row in stats.sort_values("tokens_avg").iterrows():
        print(
            f"  {row['job_type']:<14} {int(row['n_jobs']):>5} "
            f"${row['opex_p50']:>9.6f} {row['tokens_avg']:>11.2f} "
            f"{row['tokens_p75']:>11.2f} {row['tokens_p95']:>11.2f} "
            f"${row['price_usd']:>10.6f}"
        )

    print("\n  Acción: actualiza TOKEN_VALUE_USD en el Cloud Run Job:")
    print(f"\n    gcloud run jobs update gcp-cost-tracker \\")
    print(f"      --update-env-vars TOKEN_VALUE_USD={result['token_value_usd']:.6f}")
    print()


def main():
    parser = argparse.ArgumentParser(description="Calibrar el valor de un token Spark.")
    parser.add_argument("--target-margin",   type=float, default=0.30,
                        help="Margen sobre OPEX real (default: 0.30 = 30%%)")
    parser.add_argument("--anchor-job-type", type=str,   default="etl",
                        help="job_type de referencia (default: etl)")
    parser.add_argument("--anchor-tokens",   type=int,   default=5,
                        help="Tokens que debe consumir el job ancla (default: 5)")
    args = parser.parse_args()

    log.info("Cargando historial de OPEX desde GCS...")
    df = load_history()
    log.info("  %d jobs cargados.", len(df))

    result = compute_calibration(
        df,
        target_margin=args.target_margin,
        anchor_job_type=args.anchor_job_type,
        anchor_tokens=args.anchor_tokens,
    )

    print_report(result, df)


if __name__ == "__main__":
    main()
