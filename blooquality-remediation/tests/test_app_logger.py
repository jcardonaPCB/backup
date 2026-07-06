"""Tests for the centralized logging configuration (single loguru sink + stdlib intercept)."""

import logging

from app.utils.app_logger import logger, configure_logging, InterceptHandler


def test_configure_logging_installs_single_intercept_handler():
    configure_logging("acme")
    handlers = logging.root.handlers
    assert len(handlers) == 1
    assert isinstance(handlers[0], InterceptHandler)


def test_configure_logging_is_idempotent():
    configure_logging("acme")
    configure_logging("acme")
    assert len(logging.root.handlers) == 1
    assert isinstance(logging.root.handlers[0], InterceptHandler)


def test_stdlib_logging_routes_without_error():
    configure_logging("acme")
    # A stdlib logger anywhere in the app must flow through the intercept without raising.
    logging.getLogger("some.module").info("hello %s", "world")
    logging.getLogger("some.module").error("boom", exc_info=False)


def test_tenant_binding_applied():
    configure_logging("tenant-xyz")
    # The loguru logger carries the tenant in its bound extra context.
    assert logger._core.extra.get("tenant") == "tenant-xyz"


def test_noisy_libraries_quieted():
    configure_logging("acme")
    for noisy in ("py4j", "urllib3", "google", "requests"):
        assert logging.getLogger(noisy).level == logging.WARNING
