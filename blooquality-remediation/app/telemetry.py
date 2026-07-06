"""
app/telemetry.py
----------------
OpenTelemetry initialisation for the blooquality-remediation Spark job.

Sourced from bloo-monitoring/sdk/python/bloo_telemetry.py — keep in sync.

Environment variables:
    OTEL_EXPORTER_OTLP_ENDPOINT   gRPC endpoint, e.g.
                                  http://otel-gateway-opentelemetry-collector.bq-monitoring.svc:4317
                                  Leave empty to disable (safe for local dev and CI).
    OTEL_EXPORTER_OTLP_TIMEOUT    Timeout in milliseconds. Default: 5000
    SPARK_NAMESPACE                Pod namespace for resource attribution.
    K8S_CLUSTER_NAME               Cluster name stamped onto every signal.
    DEPLOYMENT_ENV                 development | staging | production
"""

import os
import logging
from contextlib import contextmanager
from typing import Generator

from opentelemetry import trace, metrics
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader

# Prefer gRPC; fall back to HTTP if grpcio conflicts with PySpark's gRPC version
try:
    from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
    from opentelemetry.exporter.otlp.proto.grpc.metric_exporter import OTLPMetricExporter
    _EXPORTER_PROTOCOL = "grpc"
except ImportError:
    try:
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter  # type: ignore
        from opentelemetry.exporter.otlp.proto.http.metric_exporter import OTLPMetricExporter  # type: ignore
        _EXPORTER_PROTOCOL = "http"
    except ImportError:
        OTLPSpanExporter = None  # type: ignore
        OTLPMetricExporter = None  # type: ignore
        _EXPORTER_PROTOCOL = "none"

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


def init_tracer(service_name: str, tenant_id: str, job_type: str) -> trace.Tracer:
    """
    Register a global TracerProvider and return a Tracer.
    No-op (returns noop tracer) when OTEL_EXPORTER_OTLP_ENDPOINT is unset.
    """
    resource = _build_resource(service_name, tenant_id, job_type)
    provider = TracerProvider(resource=resource)

    endpoint = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "")
    if endpoint and OTLPSpanExporter is not None:
        timeout_ms = int(os.getenv("OTEL_EXPORTER_OTLP_TIMEOUT", "5000"))
        kwargs = {"endpoint": endpoint}
        if _EXPORTER_PROTOCOL == "grpc":
            kwargs["insecure"] = True
            kwargs["timeout"] = timeout_ms / 1000
        exporter = OTLPSpanExporter(**kwargs)
        provider.add_span_processor(BatchSpanProcessor(exporter))
        log.info("OTEL traces → %s (%s)", endpoint, _EXPORTER_PROTOCOL)
    else:
        log.debug("OTEL traces disabled (OTEL_EXPORTER_OTLP_ENDPOINT not set)")

    trace.set_tracer_provider(provider)
    return trace.get_tracer(service_name)


def init_metrics(
    service_name: str,
    tenant_id: str,
    job_type: str,
    export_interval_seconds: int = 15,
) -> metrics.Meter:
    """
    Register a global MeterProvider and return a Meter.
    No-op when OTEL_EXPORTER_OTLP_ENDPOINT is unset.
    """
    resource = _build_resource(service_name, tenant_id, job_type)
    endpoint = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "")

    readers = []
    if endpoint and OTLPMetricExporter is not None:
        kwargs = {"endpoint": endpoint}
        if _EXPORTER_PROTOCOL == "grpc":
            kwargs["insecure"] = True
        exporter = OTLPMetricExporter(**kwargs)
        readers.append(PeriodicExportingMetricReader(
            exporter,
            export_interval_millis=export_interval_seconds * 1000,
        ))

    provider = MeterProvider(resource=resource, metric_readers=readers)
    metrics.set_meter_provider(provider)
    return metrics.get_meter(service_name)


def shutdown_telemetry() -> None:
    """
    Flush and shut down all providers.
    Call in the job's `finally` block BEFORE spark.stop().
    """
    for name, provider in [
        ("trace", trace.get_tracer_provider()),
        ("metrics", metrics.get_meter_provider()),
    ]:
        try:
            if hasattr(provider, "shutdown"):
                provider.shutdown()
        except Exception as exc:
            log.warning("%s provider shutdown error: %s", name, exc)


@contextmanager
def job_span(
    tracer: trace.Tracer,
    span_name: str,
    **attributes,
) -> Generator[trace.Span, None, None]:
    """
    Wraps a code block in a span. Sets ERROR status and records the exception
    on failure without suppressing it.

    Usage:
        with job_span(tracer, "soda_scan", source_table="my_table") as span:
            results = soda.execute()
            span.set_attribute("checks_passed", results.passed)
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
