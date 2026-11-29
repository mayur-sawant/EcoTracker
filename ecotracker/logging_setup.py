"""Central logging configuration with a rotating log file."""

from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
_configured_files: set[Path] = set()


def configure_logging(log_file: Path, level: int = logging.INFO) -> None:
    """Attach a rotating file handler and a console handler once per log file."""
    log_file = Path(log_file).resolve()
    root = logging.getLogger("ecotracker")
    root.setLevel(level)

    if log_file in _configured_files:
        return

    log_file.parent.mkdir(parents=True, exist_ok=True)
    file_handler = RotatingFileHandler(
        log_file, maxBytes=2_000_000, backupCount=5, encoding="utf-8"
    )
    file_handler.setFormatter(logging.Formatter(_FORMAT))
    root.addHandler(file_handler)

    if not any(isinstance(h, logging.StreamHandler) and not isinstance(h, RotatingFileHandler)
               for h in root.handlers):
        console = logging.StreamHandler()
        console.setFormatter(logging.Formatter(_FORMAT))
        root.addHandler(console)

    _configured_files.add(log_file)


def read_log_tail(log_file: Path, max_lines: int = 500) -> list[str]:
    """Return the last lines of the log file, newest last."""
    log_file = Path(log_file)
    if not log_file.exists():
        return []
    with open(log_file, encoding="utf-8", errors="replace") as handle:
        lines = handle.readlines()
    return [line.rstrip("\n") for line in lines[-max_lines:]]
