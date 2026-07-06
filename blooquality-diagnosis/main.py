
r"""
spark-submit `
    --conf "spark.pyspark.python=C:\Users\Juan Esteban\Desktop\Procibernetica\Blooquality\DESARROLLO\blooquality-diagnosis\.venv\Scripts\python.exe" `
    --packages "com.google.cloud:google-cloud-storage:2.4.0,org.postgresql:postgresql:42.7.4" `
    main.py `
    --path "C:\Users\Juan Esteban\Desktop\Procibernetica\Blooquality\DESARROLLO\blooquality-diagnosis\params_test_sanford_clientes.json" `
    --tenant "demo_bq"

"""
import uuid
import os
import time
from typing import Dict, Any
from injector import Injector

import psutil as _psutil

from app.config.settings import CLIArgs
from app.di.container import AppModule
from app.interfaces.config_provider import ConfigProvider
from app.services.spark import SparkService
from app.utils.app_logger import logger

from app.diagnosis import execute_diagnosis, _emit_metric
from app.telemetry import init_tracer, job_span, shutdown_telemetry
from app.reporting.reporter import report_job_complete


def main():
    """
    Main entry point for the diagnosis process.
    Orchestrates the entire workflow from configuration to result storage.
    """
    run_id = str(uuid.uuid4())
    logger.info(f"Starting BlooQuality diagnosis job with run_id: {run_id}")

    # Initialize dependency injection container
    injector = Injector([AppModule])

    # Resolve dependencies
    spark_service = injector.get(SparkService)
    args = injector.get(CLIArgs)
    config_provider = injector.get(ConfigProvider)

    tracer = init_tracer("blooquality-diagnosis", args.tenant, "diagnosis")

    exit_code = 1
    try:
        with job_span(tracer, "diagnosis_job",
                      **{"bloo.run_id": run_id, "bloo.tenant_id": args.tenant}) as span:
            # Load configuration (automatically handles local or GCS paths via provider)
            config = config_provider.get_config(args.path)
            span.set_attribute("bloo.source_count", len(config.sources))
            span.set_attribute("bloo.rule_count", len(config.rules))
            span.add_event("config_loaded")

            # Log configuration
            logger.info("Configuration loaded successfully:")
            logger.info(f"  - Rules: {len(config.rules)}")
            logger.info(f"  - Sources: {len(config.sources)}")
            logger.info(f"  - Imported rules: {len(config.imported) if config.imported else 0}")
            logger.info(f"  - Tenant: {args.tenant}")

            # Count total checks to be executed
            total_field_checks = sum(len(s.fields) * len([r for f in s.fields for r in (f.rules or [])])
                                     for s in config.sources)
            total_source_checks = sum(len(s.rules or []) for s in config.sources)

            logger.info(f"  - Field-level checks: ~{total_field_checks}")
            logger.info(f"  - Source-level checks: ~{total_source_checks}")

            # Execute diagnosis
            logger.info("="*80)
            logger.info("EXECUTING DIAGNOSIS")
            logger.info("="*80)

            span.add_event("diagnosis_started")
            _job_start = time.perf_counter()
            result = execute_diagnosis(
                run_id=run_id,
                config=config,
                spark_service=spark_service,
                tenant=args.tenant
            )
            _job_duration = time.perf_counter() - _job_start
            span.add_event("diagnosis_complete")

            checks = result.get("results", {}).get("checks", [])
            passed = sum(1 for c in checks if c.get("outcome") == "pass")
            failed = sum(1 for c in checks if c.get("outcome") == "fail")
            span.set_attribute("bloo.checks_total", len(checks))
            span.set_attribute("bloo.checks_passed", passed)
            span.set_attribute("bloo.checks_failed", failed)
            span.set_attribute("bloo.duration_s", round(_job_duration, 2))

            # Print summary
            _print_summary(run_id, result, args, config, _job_duration)

            # Report job completion metrics to the profiling API (non-fatal)
            spark_app_id = spark_service.get_spark_session().sparkContext.applicationId
            report_job_complete(
                job_name=os.getenv("HOSTNAME", spark_app_id),
                run_id=run_id,
                tenant=args.tenant,
                spark_session=spark_service.get_spark_session(),
            )

            # Determine exit code
            status = result["status"]
            span.set_attribute("bloo.status", status)
            _emit_metric("job_total", run_id=run_id, status=status, duration_s=f"{_job_duration:.2f}")
            if status == "success":
                logger.info("Job completed successfully - all checks executed")
                exit_code = 0
            elif status == "no_checks":
                logger.warning("Job completed with no checks executed")
                exit_code = 0
            else:
                logger.error(f"Job failed with status: {status}")
                exit_code = 1
    except Exception as e:
        logger.error(f"Job failed with unhandled exception: {e}")
        exit_code = 1
    finally:
        # Flush pending spans before Spark JVM shuts down
        shutdown_telemetry()
        # Always stop Spark to release the JVM and let Kubernetes detect job completion
        logger.info("Stopping SparkSession...")
        spark_service.stop()
        logger.info("SparkSession stopped")

    # os._exit() forces immediate process termination (bypasses Python cleanup and
    # non-daemon JVM threads from Cloud SQL connector that block sys.exit() in Kubernetes)
    os._exit(exit_code)


def _print_summary(run_id: str, result: Dict[str, Any], args: CLIArgs, config: Any, job_duration: float = 0.0):
    """Print detailed summary of the diagnosis process"""
    
    logger.info("")
    logger.info("=" * 100)
    logger.info(" " * 35 + "DIAGNOSIS JOB SUMMARY")
    logger.info("=" * 100)
    
    # General information
    logger.info(f"Run ID:           {run_id}")
    logger.info(f"Tenant:           {args.tenant}")
    logger.info(f"Config file:      {args.path}")
    logger.info("-" * 100)
    
    # Status
    status = result.get("status", "unknown")
    if status == "success":
        logger.info(f"Status:           ✓ SUCCESS")
    elif status == "no_checks":
        logger.info(f"Status:           ⚠ NO CHECKS EXECUTED")
    else:
        logger.info(f"Status:           ✗ FAILED")
    
    # Parse results if available
    results_data = result.get("results", {})
    checks = results_data.get("checks", [])
    
    if not checks:
        logger.info("")
        logger.info("No checks were executed. Please verify:")
        logger.info("  - Sources have rules assigned")
        logger.info("  - Fields have rules assigned")
        logger.info("  - Rules are of type 'DIAGNOSIS'")
        logger.info("=" * 100)
        return
    
    # Classify checks
    passed_checks = [c for c in checks if c.get("outcome") == "pass"]
    failed_checks = [c for c in checks if c.get("outcome") == "fail"]
    error_checks = [c for c in checks if c.get("outcome") == "error"]
    
    logger.info("")
    logger.info("-" * 100)
    logger.info("CHECK RESULTS")
    logger.info("-" * 100)
    logger.info(f"Total checks:     {len(checks)}")
    logger.info(f"  ✓ Passed:       {len(passed_checks)}")
    logger.info(f"  ✗ Failed:       {len(failed_checks)}")
    
    if len(checks) > 0:
        pass_rate = (len(passed_checks) / len(checks)) * 100
        logger.info(f"Pass rate:        {pass_rate:.2f}%")
    
    # Aggregate metrics by source
    if failed_checks:
        logger.info("")
        logger.info("-" * 100)
        logger.info("AGGREGATE METRICS")
        logger.info("-" * 100)
        
        # Group by source
        source_stats = {}
        for check in checks:
            table = check.get("table", "unknown")
            if table not in source_stats:
                source_stats[table] = {
                    "total": 0,
                    "passed": 0,
                    "failed": 0,
                    "failed_records": 0
                }
            
            source_stats[table]["total"] += 1
            if check.get("outcome") == "pass":
                source_stats[table]["passed"] += 1
            elif check.get("outcome") == "fail":
                source_stats[table]["failed"] += 1
                diagnostics = check.get("diagnostics", {})
                failed_count = diagnostics.get("value", 0)
                source_stats[table]["failed_records"] += int(failed_count) if failed_count else 0
        
        logger.info(f"{'Source Table':<40} {'Checks':>10} {'Passed':>10} {'Failed':>10} {'Bad Records':>15}")
        logger.info("-" * 100)
        
        for table, stats in sorted(source_stats.items()):
            table_short = table.split('.')[-1] if '.' in table else table
            logger.info(
                f"{table_short:<40} "
                f"{stats['total']:>10} "
                f"{stats['passed']:>10} "
                f"{stats['failed']:>10} "
                f"{stats['failed_records']:>15,}"
            )
    
    # List failed checks details
    if failed_checks:
        logger.info("")
        logger.info("-" * 100)
        logger.info("FAILED CHECKS DETAIL")
        logger.info("-" * 100)
        
        # Group by source for better readability
        checks_by_source = {}
        for check in failed_checks:
            table = check.get("table", "unknown")
            if table not in checks_by_source:
                checks_by_source[table] = []
            checks_by_source[table].append(check)
        
        for table, table_checks in sorted(checks_by_source.items()):
            logger.info(f"\n{table}:")
            
            for check in table_checks[:10]:  # Limit to first 10 per source
                check_name = check.get("name", "unknown")
                diagnostics = check.get("diagnostics", {})
                failed_count = diagnostics.get("value", 0)
                
                logger.info(f"  ✗ {check_name}")
                logger.info(f"    Failed records: {failed_count:,}")
            
            if len(table_checks) > 10:
                logger.info(f"  ... and {len(table_checks) - 10} more failed checks")
    
    # Error checks if any
    if error_checks:
        logger.info("")
        logger.info("-" * 100)
        logger.info("ERROR CHECKS")
        logger.info("-" * 100)
        for check in error_checks:
            logger.info(f"⨯ {check.get('name', 'unknown')}")
            logger.info(f"  Table: {check.get('table', 'unknown')}")
            if check.get("exception"):
                logger.info(f"  Error: {check.get('exception')}")
    
    # Summary indicators
    logger.info("")
    logger.info("-" * 100)
    logger.info("DATA QUALITY ASSESSMENT")
    logger.info("-" * 100)
    
    has_errors = results_data.get("hasErrors", False)
    has_failures = results_data.get("hasFailures", False)
    has_warnings = results_data.get("hasWarnings", False)
    
    if not has_failures and not has_errors:
        logger.info("✓ All quality checks passed - data meets quality standards")
    elif has_failures and not has_errors:
        logger.info("⚠ Quality issues detected - review failed checks above")
    elif has_errors:
        logger.info("✗ Critical errors during check execution - review error checks above")
    
    if has_warnings:
        logger.info("⚠ Warnings present - review for potential issues")
    
    # Output tables
    logger.info("")
    logger.info("-" * 100)
    logger.info("OUTPUT TABLES")
    logger.info("-" * 100)
    logger.info("✓ Control table:            bq_results.d_control")
    logger.info("✓ Summary table:            bq_results.diagnosis")
    logger.info("✓ Failed records audit:     bq_results.failed_records_audit")

    # DURATION
    logger.info("-" * 100)
    logger.info(f"Total duration:   {job_duration:.2f} s")


if __name__ == "__main__":
    main()