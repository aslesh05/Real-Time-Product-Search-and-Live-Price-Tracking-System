"""
=============================================================================
Module  : utils/logger.py
Purpose : Centralized logging configuration.

          Provides a setup_logger() factory function used by every module.
          Configures:
          - Console handler (stdout, for development)
          - File handler   (logs/app.log, for production monitoring)
          - Structured format with timestamps, module name, and log level

          In production:
          - Integrate with ELK Stack (Elasticsearch + Logstash + Kibana)
          - Or use structured JSON logging (python-json-logger) for Datadog/Splunk
=============================================================================
"""

import logging
import os
from logging.handlers import RotatingFileHandler

# ---------------------------------------------------------------------------
# Log directory — created automatically if it doesn't exist
# ---------------------------------------------------------------------------
LOG_DIR  = os.path.join(os.path.dirname(__file__), "..", "..", "logs")
LOG_FILE = os.path.join(LOG_DIR, "app.log")

# Global log level — change to logging.DEBUG for verbose output
LOG_LEVEL = logging.INFO

# Log format: timestamp | level | module_name | message
LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)-20s | %(message)s"
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

# Keep track of already-configured loggers to prevent duplicate handlers
_configured_loggers: set = set()


def setup_logger(name: str) -> logging.Logger:
    """
    Returns a logger named `name` with console + rotating file handlers.
    Idempotent: calling setup_logger("foo") twice returns the same logger
    without duplicating handlers.

    Args:
        name : A short descriptive name for the module (e.g., "amazon_scraper")

    Returns:
        A configured logging.Logger instance.
    """
    logger = logging.getLogger(name)

    # Avoid adding duplicate handlers on re-import
    if name in _configured_loggers:
        return logger

    logger.setLevel(LOG_LEVEL)

    formatter = logging.Formatter(fmt=LOG_FORMAT, datefmt=DATE_FORMAT)

    # --- Console Handler (stdout) ---
    console_handler = logging.StreamHandler()
    console_handler.setLevel(LOG_LEVEL)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    # --- Rotating File Handler ---
    # Max 10MB per file, keep 5 backup files (50MB total log storage)
    try:
        os.makedirs(LOG_DIR, exist_ok=True)
        file_handler = RotatingFileHandler(
            filename=LOG_FILE,
            maxBytes=10 * 1024 * 1024,  # 10 MB
            backupCount=5,
            encoding="utf-8",
        )
        file_handler.setLevel(LOG_LEVEL)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
    except Exception as e:
        # Non-fatal: if we can't write logs to disk, console logging still works
        logger.warning(f"Could not set up file logger: {e}")

    # Don't propagate to root logger (avoids duplicate output)
    logger.propagate = False

    _configured_loggers.add(name)
    return logger