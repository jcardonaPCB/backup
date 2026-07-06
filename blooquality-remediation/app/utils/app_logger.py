"""Central logging configuration for the BlooQuality remediation job.

A single loguru sink is the only output. Standard-library `logging` records
(first-party modules using getLogger, plus third-party libraries like requests
or py4j) are routed into loguru via an InterceptHandler, so there is exactly one
format and no duplicate emission.

Level is controlled by the LOG_LEVEL env var (default INFO). Diagnostic detail
(SQL, prompts, column lists) should be logged at DEBUG.
"""

import inspect
import logging
import os
import sys

import loguru

logger = loguru.logger

_LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()

# Concise format: time · level · tenant · module:line · message
_LOG_FORMAT = (
    "<green>{time:YYYY-MM-DD HH:mm:ss}</green> "
    "<level>{level: <7}</level> "
    "<cyan>{extra[tenant]}</cyan> "
    "<dim>{name}:{line}</dim> - <level>{message}</level>"
)

# Single sink, tenant defaults to "-" until configure_logging() binds the real one.
logger.remove()
logger.configure(extra={"tenant": "-"})
logger.add(sys.stderr, level=_LOG_LEVEL, format=_LOG_FORMAT, enqueue=False)


class InterceptHandler(logging.Handler):
    """Route stdlib logging records into loguru (official loguru pattern)."""

    def emit(self, record: logging.LogRecord) -> None:
        try:
            level = logger.level(record.levelname).name
        except ValueError:
            level = record.levelno

        # Walk back to the caller frame so {name}:{line} attributes the real module
        # (canonical loguru recipe — skips internal logging frames).
        frame, depth = inspect.currentframe(), 0
        while frame and (depth == 0 or frame.f_code.co_filename == logging.__file__):
            frame = frame.f_back
            depth += 1

        logger.opt(depth=depth, exception=record.exc_info).log(
            level, record.getMessage()
        )


_CONFIGURED = False


def configure_logging(tenant: str | None = None) -> None:
    """Install the single logging pipeline. Idempotent; safe to call once at startup.

    Routes all stdlib logging through loguru, quiets noisy libraries, and binds
    the tenant onto every subsequent log line.
    """
    global _CONFIGURED

    logging.root.handlers = [InterceptHandler()]
    logging.root.setLevel(_LOG_LEVEL)

    # Quiet chatty third-party loggers — their detail belongs at DEBUG only.
    for noisy in ("py4j", "urllib3", "google", "requests"):
        logging.getLogger(noisy).setLevel(logging.WARNING)

    logger.configure(extra={"tenant": tenant or "-"})
    _CONFIGURED = True
