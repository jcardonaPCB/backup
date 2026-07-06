"""
bloo_telemetry.py
-----------------
Shared OpenTelemetry initialisation for all Blooquality Spark jobs.

Usage:
    from bloo_telemetry import init_tracer, record_job_cost

    tracer = init_tracer("blooquality-diagnosis", tenant_id=args.tenant, job_type="diagnosis")

    with tracer.start_as_current_span("diagnosis_job") as span:
        span.set_attribute("bloo.source_table", args.source_table)
        ...
        span.set_attribute("bloo.rows_processed", row_count)
        span.set_attribute("bloo.cost_usd", total_cost_usd)

Configuration (environment variables):
    OTEL_EXPORTER_OTLP_ENDPOINT   gRPC endpoint of the OTEL Gateway, e.g.
                                  http://otel-gateway-opentelemetry-collector.bq-monitoring.svc:4317
                                  Leave empty to disable telemetry (local dev, CI).
    OTEL_EXPORTER_OTLP_TIMEOUT    Export timeout in milliseconds. Default: 5000
    SPARK_NAMESPACE                Kubernetes namespace for resource attribution.
    K8S_CLUSTER_NAME               Cluster name stamped onto every signal.
    DEPLOYMENT_ENV                 development | staging | production
"""

import os
import logging
from contextlib import contextmanager
from typing import Generator

from opentelemetry import trace, metrics
from opentelemetry.sdk.resources import Resource, OTELResourceDetector
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader

try:
    from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
    from opentelemetry.exporter.otlp.proto.grpc.metric_exporter import OTLPMetricExporter
    _OTLP_AVAILABLE = True
except ImportError:
    _OTLP_AVAILABLE = False

log = logging.getLogger(__name__)


def _build_resource(service_name: str, tenant_id: str, job_type: str) -> Resource:
    return Resource.create({
        "service.name": service_name,
        "service.version": os.getenv("IMAGE_TAG", "dev"),
        "bloo.tenant_id": tenant_id,
        "bloo.job_type": job_type,
        "k8s.namespace.name": os.getenv("SPARK_NAMESPACE", "bloo-spark"),
        "k8s.cluster.name": os.getenv("K8S_CLUSTER_NAME", "local"),
        "deployment.environment": os.getenv("DEPLOYMENT_ENV", "development"),
    })


def init_tracer(
    service_name: str,
    tenant_id: str,
    job_type: str,
) -> trace.Tracer:
    """
    Initialise and register a global TracerProvider.
    Returns a Tracer for the calling module.
    If OTEL_EXPORTER_OTLP_ENDPOINT is unset, falls back to a no-op provider
    so the instrumentation is safe in local dev without any collector running.
    """
    resource = _build_resource(service_name, tenant_id, job_type)
    provider = TracerProvider(resource=resource)

    endpoint = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "")
    if endpoint and _OTLP_AVAILABLE:
        timeout_ms = int(os.getenv("OTEL_EXPORTER_OTLP_TIMEOUT", "5000"))
        exporter = OTLPSpanExporter(
            endpoint=endpoint,
            insecure=True,
            timeout=timeout_ms / 1000,
        )
        provider.add_span_processor(BatchSpanProcessor(exporter))
        log.info("OTEL traces → %s", endpoint)
    else:
        if not endpoint:
            log.info("OTEL_EXPORTER_OTLP_ENDPOINT not set — traces disabled (local mode)")
        elif not _OTLP_AVAILABLE:
            log.warning("opentelemetry-exporter-otlp-proto-grpc not installed — traces disabled")

    trace.set_tracer_provider(provider)
    return trace.get_tracer(service_name)


def init_metrics(
    service_name: str,
    tenant_id: str,
    job_type: str,
    export_interval_seconds: int = 15,
) -> metrics.Meter:
    """
    Initialise and register a global MeterProvider.
    Returns a Meter for the calling module.
    """
    resource = _build_resource(service_name, tenant_id, job_type)
    endpoint = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "")

    readers = []
    if endpoint and _OTLP_AVAILABLE:
        exporter = OTLPMetricExporter(endpoint=endpoint, insecure=True)
        readers.append(PeriodicExportingMetricReader(
            exporter,
            export_interval_millis=export_interval_seconds * 1000,
        ))

    provider = MeterProvider(resource=resource, metric_readers=readers)
    metrics.set_meter_provider(provider)
    return metrics.get_meter(service_name)


def shutdown_telemetry() -> None:
    """
    Flush and shut down all providers. Call in the job's `finally` block,
    BEFORE spark.stop(), to ensure all pending spans are exported.
    """
    try:
        tp = trace.get_tracer_provider()
        if hasattr(tp, "shutdown"):
            tp.shutdown()
    except Exception as exc:
        log.warning("Trace provider shutdown error: %s", exc)

    try:
        mp = metrics.get_meter_provider()
        if hasattr(mp, "shutdown"):
            mp.shutdown()
    except Exception as exc:
        log.warning("Metrics provider shutdown error: %s", exc)


@contextmanager
def job_span(
    tracer: trace.Tracer,
    span_name: str,
    **attributes,
) -> Generator[trace.Span, None, None]:
    """
    Context manager that wraps a job phase in a span and records
    standard Bloo attributes. Sets span status to ERROR on exception.

    Example:
        with job_span(tracer, "soda_scan", source_table="my_table") as span:
            results = soda.execute()
            span.set_attribute("bloo.checks_passed", results.passed)
    """
    with tracer.start_as_current_span(span_name) as span:
        for key, value in attributes.items():
            span.set_attribute(key, value)
        try:
            yield span
        except Exception as exc:
            span.record_exception(exc)
            span.set_status(trace.StatusCode.ERROR, str(exc))
            raise
