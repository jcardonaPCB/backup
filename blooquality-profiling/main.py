import os
import sys
import time

from dotenv import load_dotenv

from injector import Injector

from app.config.settings import AppSettings, CLIArgs
from app.di.container import AppModule
from app.interfaces.database_config_provider import DatabaseConfigProvider
from app.utils.logger import logger

from app.profiling import create_spark_session_production, ProductionDataProfiler, TARGET_SCHEMA
from app.llm.prompt_builder import build_prompt, profiling_output_to_rows
from app.llm.rule_recommender import load_model, run_inference, correct_column_names
from app.telemetry import init_tracer, job_span, shutdown_telemetry
from app.reporting.reporter import report_job_complete

load_dotenv()


# ─────────────────────────────────────────────────────────────────────────────
# Resource tracker — RSS / CPU snapshots + K8s sizing recommendations
# ─────────────────────────────────────────────────────────────────────────────

try:
    import psutil as _psutil
    _PSUTIL_AVAILABLE = True
except ImportError:
    _psutil = None
    _PSUTIL_AVAILABLE = False


class _ResourceTracker:
    """
    Lightweight RSS / CPU tracker. Graceful no-op when psutil is not installed.

    Captures process memory (RSS, VMS) and cumulative CPU time at labelled
    checkpoints, then computes K8s pod sizing recommendations from the peaks.
    """

    def __init__(self):
        self._proc = _psutil.Process(os.getpid()) if _PSUTIL_AVAILABLE else None
        self._start_ts = time.time()
        self.snaps: dict[str, dict] = {}
        self._baseline_rss: float = 0.0

    def snap(self, label: str) -> None:
        """Capture and log a resource snapshot.

        RSS includes child processes (e.g. Spark JVM subprocess) so that the
        Spark phase shows the real total memory used by the pod cgroup.
        """
        now = time.time()
        if self._proc:
            try:
                procs = [self._proc] + self._proc.children(recursive=True)
                rss   = sum(p.memory_info().rss for p in procs if p.is_running())
                vms   = sum(p.memory_info().vms for p in procs if p.is_running())
                cpu   = self._proc.cpu_times()
            except (_psutil.NoSuchProcess, _psutil.AccessDenied):
                rss = self._proc.memory_info().rss
                vms = self._proc.memory_info().vms
                cpu = self._proc.cpu_times()
            rss_mb = rss / 1024 / 1024
            vms_mb = vms / 1024 / 1024
            user_s = cpu.user
            sys_s  = cpu.system
        else:
            rss_mb = vms_mb = user_s = sys_s = None

        entry = {
            "ts": now, "elapsed": now - self._start_ts,
            "rss_mb": rss_mb, "vms_mb": vms_mb,
            "cpu_user_s": user_s, "cpu_sys_s": sys_s,
        }
        self.snaps[label] = entry

        if label == "baseline" and rss_mb is not None:
            self._baseline_rss = rss_mb

        if rss_mb is None:
            return

        delta = rss_mb - self._baseline_rss
        sign  = "+" if delta >= 0 else ""
        logger.info(
            f"[MEM] {label:<36} RSS={rss_mb:>7.0f} MB  "
            f"({sign}{delta:.0f} MB vs baseline)  "
            f"VMS={vms_mb:.0f} MB  t={entry['elapsed']:.1f}s"
        )

    def phase_cpu(self, start_label: str, end_label: str) -> str:
        """Human-readable CPU summary for a phase."""
        s = self.snaps.get(start_label, {})
        e = self.snaps.get(end_label, {})
        if not (s.get("cpu_user_s") is not None and e.get("cpu_user_s") is not None):
            return "n/a"
        user = e["cpu_user_s"] - s["cpu_user_s"]
        sys_ = e["cpu_sys_s"]  - s["cpu_sys_s"]
        wall = e["elapsed"]    - s["elapsed"]
        avg  = (user + sys_) / wall if wall > 0 else 0
        return f"user={user:.1f}s  sys={sys_:.1f}s  wall={wall:.1f}s  avg_threads≈{avg:.1f}"

    @staticmethod
    def _ceil_mem(mb: float) -> str:
        """Round up to next 256 MB boundary, format as Spark memory string."""
        step = 256
        rounded = (int(mb / step) + 1) * step
        if rounded >= 1024 and rounded % 1024 == 0:
            return f"{rounded // 1024}g"
        return f"{rounded}m"

    def k8s_summary(self, spark_labels: list[str], llm_labels: list[str]) -> None:
        """Print K8s pod sizing recommendations derived from measured peaks."""
        if not self._proc:
            logger.info("[K8S] psutil not installed — install it to get sizing recommendations.")
            return

        def peak(labels: list[str]) -> float:
            vals = [
                self.snaps[l]["rss_mb"]
                for l in labels
                if l in self.snaps and self.snaps[l]["rss_mb"] is not None
            ]
            return max(vals) if vals else 0.0

        spark_peak = peak(spark_labels)
        llm_peak   = peak(llm_labels)
        baseline   = self._baseline_rss

        # JVM heap ≈ 65% of the RSS increase above baseline during Spark phase
        spark_delta   = spark_peak - baseline
        jvm_heap_mb   = max(spark_delta * 0.65, 512)
        spark_overhead = spark_delta - jvm_heap_mb
        # memoryOverhead must fit both: Spark non-heap AND LLM phase (runs after JVM freed)
        overhead_mb   = max(llm_peak, spark_overhead) * 1.25   # +25% safety buffer
        total_mb      = jvm_heap_mb + overhead_mb

        spark_cpu = self.phase_cpu(spark_labels[0], spark_labels[-1]) if len(spark_labels) >= 2 else "n/a"
        llm_cpu   = self.phase_cpu(llm_labels[0], llm_labels[-1])     if len(llm_labels)   >= 2 else "n/a"

        logger.info("=" * 50)
        logger.info("RESOURCE SUMMARY K8S")
        logger.info(f"  Baseline RSS:                   {baseline:>7.0f} MB")
        logger.info(f"  Peak RSS  [Spark phase]:         {spark_peak:>7.0f} MB")
        logger.info(f"  Peak RSS  [LLM phase]:           {llm_peak:>7.0f} MB  (after spark.stop)")
        logger.info(f"  CPU       [Spark phase]:         {spark_cpu}")
        logger.info(f"  CPU       [LLM phase]:           {llm_cpu}")
        logger.info(f"  SparkPodSpec driver:")
        logger.info(f"    memory          = \"{self._ceil_mem(jvm_heap_mb)}\"")
        logger.info(f"    memoryOverhead  = \"{self._ceil_mem(overhead_mb)}\"")
        logger.info(f"    Total pod limit:  ~{total_mb:.0f} MB")
        logger.info("=" * 50)


# ─────────────────────────────────────────────────────────────────────────────
# Autodiagnosis LLM — ejecutado en la misma sesión tras el perfilado
# ─────────────────────────────────────────────────────────────────────────────

def _run_autodiagnosis(
    results: dict,
    source_id: int,
    db_config,
    tracker: "_ResourceTracker",
) -> None:
    """
    Ejecuta el autodiagnosis LLM sobre los resultados de perfilado en memoria.
    Reutiliza profiling_output_to_rows() — no re-lee la BD.
    Escribe en bq_results.autodiagnosis_results via pg8000.
    """


    from analyze import (_make_connection, fetch_field_metadata, save_result,
                         save_findings, save_details, _enrich_findings_with_blooquality)

    logger.info("=" * 60)
    logger.info("Iniciando autodiagnosis LLM...")
    logger.info(f"  run_id:    {results['run_id']}")
    logger.info(f"  source_id: {source_id}")

    # Resolver nombre del modelo — sólo modo servidor remoto
    server_url = os.getenv("LLM_SERVER_URL", "http://gemma4-e2b-service.ml.svc.cluster.local").strip()

    model_path = ""
    model_name = os.getenv("LLM_MODEL_NAME", "")
    logger.info(f"  servidor:  {server_url}  (modelo: {model_name})")

    # ── Fase 1: leer metadata y construir prompt (conexión abierta brevemente) ──
    conn = _make_connection(db_config)
    try:
        profiling_rows = profiling_output_to_rows(results)
        field_metadata = fetch_field_metadata(conn, source_id)
    finally:
        # Cerrar ANTES de la inferencia — el LLM puede tardar >2 min y la conexión
        # SSL al servidor remoto expira si se deja inactiva.
        try:
            conn.close()
        except Exception:
            pass

    logger.info(f"Tabla: {results['table_name']} ({len(profiling_rows)} columnas)")

    system_prompt, user_message = build_prompt(
        results["table_name"],
        profiling_rows,
        field_metadata,
        correlations=results.get("correlation_pairs", []),
    )
    logger.info(f"Prompt construido ({len(user_message)} caracteres)")

    # ── Fase 2: inferencia LLM (sin conexión a BD activa) ──────────────────────
    try:
        tracker.snap("before model load")
        model = load_model(model_path)   # returns None when LLM_SERVER_URL is set
        tracker.snap("after model load")

        analysis = run_inference(model, system_prompt, user_message, model_name)
        tracker.snap("after inference")
    except Exception as e:
        logger.error(f"Error en autodiagnosis LLM: {e}")
        logger.warning("El perfilado ya fue guardado — autodiagnosis fallido no afecta los resultados base")
        return

    valid_columns = [r["column_name"] for r in profiling_rows]
    analysis = correct_column_names(analysis, valid_columns)

    logger.info(f"Sugerencias: {len(analysis.get('rule_suggestions', []))} | "
                f"Hallazgos: {len(analysis.get('findings', []))}")

    # ── Fase 3: persistir resultados (nueva conexión) ──────────────────────────
    conn = _make_connection(db_config)
    try:
        analysis = _enrich_findings_with_blooquality(analysis)
        save_result(conn, results["run_id"], source_id, analysis,
                    column_count=len(profiling_rows),
                    row_count=results["record_count"])
        save_findings(conn, results["run_id"], source_id, analysis,
                      results["table_name"])
        save_details(
            conn,
            results["run_id"],
            source_id,
            results["table_name"],
            analysis,
            profiling_rows,
            results["record_count"],
        )
        logger.info("Autodiagnosis completado exitosamente")
        logger.info(f"  Modelo: {model_name}")
        logger.info(f"  Tokens: {analysis.get('prompt_tokens')}/{analysis.get('completion_tokens')}")
        logger.info("=" * 60)
    except Exception as e:
        logger.error(f"Error guardando autodiagnosis: {e}")
        logger.warning("Inferencia completada pero no se pudieron guardar los resultados")
    finally:
        try:
            conn.close()
        except Exception:
            pass

def main():
    """Función principal del script de producción"""
    tracker = _ResourceTracker()
    tracker.snap("baseline")

    # Parse argumentos
    injector = Injector([AppModule])
    args     = injector.get(CLIArgs)
    settings = injector.get(AppSettings)
    db_config_provider = injector.get(DatabaseConfigProvider)
    db_config = db_config_provider.get_db_config(args.tenant)

    tracer = init_tracer("blooquality-profiling", args.tenant, "profiling")

    # Setup logging
    env = settings.blooquality_env.lower()
    logger.info("Iniciando perfilado de datos en producción")
    logger.info("= " *80)
    logger.info(f"Tabla fuente:      {args.source_table}")
    logger.info(f"Schema destino:    {TARGET_SCHEMA}")
    logger.info(f"Fracción muestra:  {args.sample_fraction *100}%")
    logger.info(f"Ambiente:          {env}  {'(LLM habilitado)' if env == 'sandbox' else '(solo perfilado)'}")
    logger.info("= " *80)

    start_time = time.time()
    spark = None

    try:
        with job_span(tracer, "profiling_job",
                      **{"bloo.tenant_id": args.tenant,
                         "bloo.source_table": args.source_table,
                         "bloo.sample_fraction": args.sample_fraction}) as span:
            # 1. Obtener credenciales de base de datos
            logger.info("Obteniendo credenciales de base de datos...")
            logger.info(f"Conectando a: {db_config.host}")

            # 2. Crear sesión Spark
            logger.info("Inicializando Spark para producción...")
            spark = create_spark_session_production(f"DataProfiling-{args.source_table.replace('.', '_')}")
            logger.info(f"Spark inicializado - App ID: {spark.sparkContext.applicationId}")
            logger.info(f"Versión de Spark: {spark.version}")
            tracker.snap("after Spark init")
            span.add_event("spark_initialized", {"spark.app_id": spark.sparkContext.applicationId})

            # 3. Inicializar profiler
            profiler = ProductionDataProfiler(spark, db_config)

            # 4. Cargar datos
            logger.info("Cargando datos fuente...")
            source_df, record_count = profiler.load_source_data(args.source_table, args.sample_fraction)
            tracker.snap("after data load")
            span.set_attribute("bloo.record_count", record_count)
            span.add_event("data_loaded", {"record_count": record_count})

            # 5. Ejecutar perfilado
            logger.info("Ejecutando perfilado DAMA (PySpark + Cuallee + SodaCore)...")
            profiling_start = time.time()

            results = profiler.run_profiling(source_df, args.source_table, record_count)

            profiling_duration = time.time() - profiling_start
            profiler._profiling_duration = profiling_duration

            logger.info(f"Perfilado completado en {profiling_duration:.2f} segundos")
            tracker.snap("after profiling")
            span.set_attribute("bloo.column_count", results.get("column_count", 0))
            span.set_attribute("bloo.metrics_count", len(results.get("analysis_metrics", [])))
            span.add_event("profiling_complete", {"duration_s": round(profiling_duration, 2)})

            # 7. Guardar resultados
            logger.info("Guardando resultados...")
            profiler.save_profiling_results(results)
            tracker.snap("after save (Spark peak)")

            spark_app_id = spark.sparkContext.applicationId

            # 8. Cerrar Spark ANTES del autodiagnosis LLM.
            #    El modelo GGUF (~750 MB) + JVM de Spark (~512 MB+) superan el límite
            #    de memoria del pod en K8s → OOM kill silencioso.
            #    Spark ya terminó su trabajo; liberamos la JVM antes de cargar el modelo.
            logger.info("Cerrando sesión Spark (liberar memoria para LLM)...")
            spark.stop()
            spark = None
            tracker.snap("after spark.stop")

            # 9. Autodiagnosis LLM (requiere --source_id Y ambiente sandbox)
            if args.source_id and env == "sandbox":
                span.add_event("llm_autodiagnosis_started", {"source_id": str(args.source_id)})
                _run_autodiagnosis(results, args.source_id, db_config, tracker)
            elif args.source_id and env != "sandbox":
                logger.info(
                    f"Autodiagnosis omitido — ambiente '{env}' no es sandbox. "
                    "Define BLOOQUALITY_ENV=sandbox para habilitarlo."
                )
            else:
                logger.info("Autodiagnosis omitido (usa --source_id para activarlo)")

            # 10. Reportar métricas de consumo al API de profiling (non-fatal)
            report_job_complete(
                job_name=os.getenv("HOSTNAME", spark_app_id),
                run_id=results["run_id"],
                tenant=args.tenant,
            )

            # 11. Resumen final
            total_duration = time.time() - start_time
            span.set_attribute("bloo.duration_s", round(total_duration, 2))
            span.set_attribute("bloo.status", "success")

            logger.info("= " *80)
            logger.info("PERFILADO COMPLETADO EXITOSAMENTE")
            logger.info(f"Registros procesados: {record_count:,}")
            logger.info(f"Columnas analizadas: {results['column_count']}")
            logger.info(f"Métricas generadas: {len(results['analysis_metrics'])}")
            logger.info(f"Tiempo total: {total_duration:.2f} segundos")
            logger.info(f"Spark App ID: {spark_app_id}")
            logger.info("= " *80)

            tracker.k8s_summary(
                spark_labels=["baseline", "after Spark init", "after data load",
                              "after profiling", "after save (Spark peak)"],
                llm_labels  =["after spark.stop", "before model load",
                              "after model load", "after inference"],
            )

            return 0

    except Exception as e:
        logger.error(f"ERROR CRÍTICO: {e}")
        raise

    finally:
        shutdown_telemetry()
        if spark:
            logger.info("Cerrando sesión Spark...")
            spark.stop()


if __name__ == "__main__":
    sys.exit(main())