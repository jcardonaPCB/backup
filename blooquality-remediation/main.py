r"""
spark-submit `
  --conf "spark.pyspark.python=C:\Users\juanc\Downloads\Procibernetica\Blooquality\DESARROLLO\blooquality-remediation\.venv\Scripts\python.exe" `
  --packages "com.google.cloud:google-cloud-storage:2.4.0,org.postgresql:postgresql:42.7.4" `
  main.py `
  --path "C:\Users\juanc\Downloads\Procibernetica\Blooquality\DESARROLLO\blooquality-remediation\sanford_rules.json" `
  --tenant "sandford"

"""

import uuid
import sys
import json
from datetime import datetime
from typing import List, Dict, Any

from injector import Injector

from app.remediation import DataRemediator
from app.di.container import AppModule
from app.service.spark import SparkService
from app.interfaces.config_provider import ConfigProvider
from app.config.settings import AppSettings, CLIArgs
from app.utils.app_logger import logger, configure_logging
from app.reporting.reporter import report_job_complete


def main():
    """Punto de entrada principal para el job de remediación"""
    run_id = str(uuid.uuid4())
    start_time = datetime.now()

    # Initialize dependency injection - args are parsed inside AppModule
    injector = Injector([AppModule])

    # Get dependencies from injector
    spark_service = injector.get(SparkService)
    config_provider = injector.get(ConfigProvider)
    args = injector.get(CLIArgs)
    settings = injector.get(AppSettings)

    # Bind the single logging pipeline with the tenant context.
    configure_logging(args.tenant)
    logger.info(f"Starting BlooQuality remediation job | run_id={run_id}")

    # Load configuration (automatically handles local or GCS paths via provider)
    config = config_provider.get_config(args.path)
    logger.info(
        f"Config loaded | rules={len(config.rules)} sources={len(config.sources)} "
        f"imported={len(config.imported)} schemas={args.source_schema}->{args.target_schema} "
        f"sample={args.sample_fraction}"
    )

    # Initialize DataRemediator
    remediator = DataRemediator(
        spark_service=spark_service,
        config=config,
        settings=settings,
        tenant_id=args.tenant,
        source_schema=args.source_schema
    )

    # Process each source
    results = []
    for source in config.sources:
        logger.info(f"Processing source: {source.sourceTable} (id={source.id})")

        try:
            result = remediator.run_complete_remediation(
                source_id=source.id,
                run_id=run_id,
                sample_fraction=args.sample_fraction,
                calculate_metrics=True,
                target_schema=args.target_schema
            )

            results.append(result)

            # One-line per-source result; versioned table appended if created.
            versioned = ""
            if result.get('versioned_table'):
                versioned = f" versioned={result['versioned_table']}({result['versioned_record_count']:,})"
            logger.info(
                f"✓ {source.sourceTable} | records={result['total_records']:,} "
                f"need_fix={result['records_needing_remediation']:,} "
                f"fixed={result['total_transformed']:,} failed={result['total_failed']:,} "
                f"rate={result['success_rate']:.2f}%{versioned}"
            )

        except Exception as e:
            logger.opt(exception=True).error(f"✗ Error processing source {source.sourceTable}: {e}")
            results.append({
                "status": "error",
                "source_table": source.sourceTable,
                "error": str(e),
                "error_type": type(e).__name__
            })

    # Capture end time
    end_time = datetime.now()

    # Print summary
    _print_summary(run_id, results, args)

    # Export detailed log to JSON; flag diagnosis findings as remediated on success.
    uploaded = _export_detailed_log_to_json(
        run_id, results, args, start_time, end_time,
        gcs_output_path=settings.output_bucket,
    )
    if uploaded:
        _flag_diagnosis_remediated(results, gcs_base=settings.diagnosis_failed_records_bucket)

    # Check for errors
    failed = [r for r in results if r.get("status") == "error"]

    # Report job completion metrics to the profiling API (non-fatal, only on full success)
    if not failed:
        spark_app_id = spark_service.get_spark_session().sparkContext.applicationId
        report_job_complete(
            job_name=settings.hostname or spark_app_id,
            run_id=run_id,
            tenant=args.tenant,
            spark_session=spark_service.get_spark_session(),
        )

    if failed:
        logger.warning(f"Job completed with {len(failed)} failed source(s)")
        sys.exit(1)
    else:
        logger.info("Job completed successfully - all sources processed")
        sys.exit(0)


def _export_detailed_log_to_json(
        run_id: str,
        results: List[Dict[str, Any]],
        args: CLIArgs,
        start_time: datetime,
        end_time: datetime,
        output_file: str = "output.json",
        gcs_output_path: str | None = None,
        ):
    """Export detailed execution log to JSON file"""

    # Calculate aggregate metrics
    successful = [r for r in results if r.get("status") == "success"]
    failed = [r for r in results if r.get("status") == "error"]

    total_records = sum(r.get("total_records", 0) for r in successful)
    total_remediated = sum(r.get("records_needing_remediation", 0) for r in successful)
    total_transformed = sum(r.get("total_transformed", 0) for r in successful)
    total_failed_transforms = sum(r.get("total_failed", 0) for r in successful)
    total_unique_records_transformed = sum(r.get("unique_records_transformed", 0) for r in successful)

    # Build detailed log structure
    detailed_log = {
        "execution_metadata": {
            "run_id": run_id,
            "tenant_id": args.tenant,
            "config_file": args.path,
            "sample_fraction": args.sample_fraction,
            "source_schema": args.source_schema,
            "target_schema": args.target_schema,
            "start_time": start_time.isoformat(),
            "end_time": end_time.isoformat(),
            "execution_time_seconds": int((end_time - start_time).total_seconds()),
            "total_sources": len(results),
            "successful_sources": len(successful),
            "failed_sources": len(failed)
        },
        "aggregate_metrics": {
            "total_records_processed": total_records,
            "records_needing_remediation": total_remediated,
            "records_needing_remediation_percent": round((total_remediated/total_records*100) if total_records > 0 else 0, 2),
            "successfully_transformed": total_transformed,
            "failed_transformations": total_failed_transforms,
            "unique_records_transformed": total_unique_records_transformed,
            "overall_success_rate": round((total_unique_records_transformed / total_records * 100) if total_records > 0 else 100.0, 2)
        },
        "sources": [],
        "errors": []
    }

    # Add details for each successful source
    for result in successful:
        source_detail = {
            "source_table": result.get("source_table"),
            "status": result.get("status"),
            "versioned_table": result.get("versioned_table"),
            "versioned_record_count": result.get("versioned_record_count", 0),
            "enriched_table": result.get("enriched_table"),
            "enriched_record_count": result.get("enriched_record_count", 0),
            "metrics": {
                "total_records": result.get("total_records", 0),
                "records_needing_remediation": result.get("records_needing_remediation", 0),
                "records_needing_remediation_percent": round(
                    (result.get("records_needing_remediation", 0) / result.get("total_records", 1) * 100)
                    if result.get("total_records", 0) > 0 else 0, 2
                ),
                "total_transformed": result.get("total_transformed", 0),
                "total_failed": result.get("total_failed", 0),
                "unique_records_transformed": result.get("unique_records_transformed", 0),
                "success_rate": round(result.get("success_rate", 0), 2)
            },
            "rules_breakdown": result.get("rules_breakdown", []),
            "multi_rule_records": result.get("multi_rule_records", []),
            "ai_fun_summary": result.get("ai_fun_summary", []),
            "ai_enrichment_summary": result.get("ai_enrichment_summary", []),
        }
        detailed_log["sources"].append(source_detail)

    # Add details for each failed source
    for result in failed:
        error_detail = {
            "source_table": result.get("source_table"),
            "status": "error",
            "error_message": result.get("error", "Unknown error"),
            "error_type": result.get("error_type", "UnknownError")
        }
        detailed_log["errors"].append(error_detail)

    print("YES")

    # Write to JSON file (local) and upload to GCS if running in cloud
    json_content = json.dumps(detailed_log, indent=2, ensure_ascii=False)

    try:
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(json_content)
        logger.info(f"Detailed execution log exported to: {output_file}")
    except Exception as e:
        logger.error(f"Failed to export detailed log to local file: {str(e)}")

    # Upload to GCS
    if not gcs_output_path:
        logger.info("OUTPUT_BUCKET not set — skipping GCS upload")
        return False

    try:
        from google.cloud import storage
        if not gcs_output_path.startswith("gs://"):
            raise ValueError(f"gcs_output_path must start with 'gs://', got: {gcs_output_path!r}")
        without_scheme = gcs_output_path[5:]
        bucket_name, _, prefix = without_scheme.partition("/")
        blob_path = f"{prefix.rstrip('/')}/{run_id}_output.json"
        gcs_uri = f"gs://{bucket_name}/{blob_path}"
        gcs_client = storage.Client()
        bucket = gcs_client.bucket(bucket_name)
        blob = bucket.blob(blob_path)
        blob.upload_from_filename(output_file, content_type="application/json")
        logger.info(f"output.json uploaded to {gcs_uri}")
        return True
    except Exception as e:
        logger.warning(f"Could not upload output.json to GCS: {e}")
        return False


def _flag_diagnosis_remediated(results: List[Dict[str, Any]], gcs_base: str) -> None:
    """
    After a successful output.json GCS upload, update the _manifest.json for each
    successfully remediated table from status=pending to status=remediated.
    Non-fatal: failures are logged but do not affect the job exit code.
    """
    import json as _json
    from google.cloud import storage as _gcs

    bucket_name = gcs_base.replace("gs://", "").split("/")[0]
    blob_prefix = gcs_base.replace("gs://", "").partition("/")[2]

    try:
        client = _gcs.Client()
        bucket = client.bucket(bucket_name)
    except Exception as e:
        logger.warning(f"Could not initialise GCS client for diagnosis flagging: {e}")
        return

    for r in results:
        if r.get("status") != "success" or not r.get("source_table"):
            continue
        base_table = r["source_table"].split(".")[-1]
        manifest_blob_path = f"{blob_prefix}/{base_table}/_manifest.json"
        try:
            blob = bucket.blob(manifest_blob_path)
            if not blob.exists():
                continue
            manifest = _json.loads(blob.download_as_text())
            if manifest.get("status") != "pending":
                continue
            manifest["status"] = "remediated"
            manifest["remediated_at"] = datetime.now().isoformat()
            blob.upload_from_string(
                _json.dumps(manifest, indent=2), content_type="application/json"
            )
            logger.info(f"✓ Diagnosis findings flagged remediated: {base_table}")
        except Exception as e:
            logger.warning(f"Could not flag diagnosis manifest for {base_table}: {e}")


def _print_summary(run_id: str, results: List[Dict[str, Any]], args: CLIArgs):
    """Resumen compacto del run: agregado a INFO, desglose por source a DEBUG."""

    successful = [r for r in results if r.get("status") == "success"]
    failed = [r for r in results if r.get("status") == "error"]

    if successful:
        total_records = sum(r["total_records"] for r in successful)
        total_remediated = sum(r["records_needing_remediation"] for r in successful)
        total_transformed = sum(r["total_transformed"] for r in successful)
        total_failed_transforms = sum(r["total_failed"] for r in successful)
        total_unique = sum(r.get("unique_records_transformed", 0) for r in successful)
        rate = (total_unique / total_records * 100) if total_records > 0 else 100.0

        logger.info(
            f"SUMMARY run_id={run_id} tenant={args.tenant} | "
            f"sources={len(results)} ok={len(successful)} failed={len(failed)} | "
            f"records={total_records:,} need_fix={total_remediated:,} "
            f"transformed={total_transformed:,} unique={total_unique:,} "
            f"failed_tx={total_failed_transforms:,} rate={rate:.2f}%"
        )

        # Per-source breakdown only at DEBUG.
        for r in successful:
            table = r['source_table'].split('.')[-1]
            logger.debug(
                f"  {table:<40} records={r['total_records']:,} "
                f"need_fix={r['records_needing_remediation']:,} fixed={r['total_transformed']:,} "
                f"failed={r['total_failed']:,} rate={r['success_rate']:.2f}%"
            )
    else:
        logger.info(
            f"SUMMARY run_id={run_id} tenant={args.tenant} | "
            f"sources={len(results)} ok=0 failed={len(failed)}"
        )

    for r in failed:
        logger.warning(f"✗ {r['source_table']}: {r['error']}")


if __name__ == "__main__":
    main()
