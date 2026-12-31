"""Structured logging configuration."""

import logging


def configure_logging(level: str = "INFO") -> None:
    """Configure root application logging format and level."""
    logging.basicConfig(
        level=level.upper(),
        format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    )
