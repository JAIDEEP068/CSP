"""Rotating file logging plus a global uncaught-exception handler."""
from __future__ import annotations

import logging
import sys
import threading
from logging.handlers import RotatingFileHandler
from pathlib import Path

_FMT = "%(asctime)s %(levelname)-7s %(name)s: %(message)s"
_in_hook = False


def setup_logging(log_dir: Path, level: int = logging.INFO) -> logging.Logger:
    log_dir.mkdir(parents=True, exist_ok=True)
    root = logging.getLogger()
    root.setLevel(level)
    for h in list(root.handlers):
        if getattr(h, "_studyplanner", False):
            root.removeHandler(h)
            h.close()
    file_h = RotatingFileHandler(log_dir / "app.log", maxBytes=1_000_000, backupCount=5, encoding="utf-8")
    file_h.setFormatter(logging.Formatter(_FMT))
    file_h._studyplanner = True  # type: ignore[attr-defined]
    root.addHandler(file_h)
    if sys.stderr is not None:
        console = logging.StreamHandler()
        console.setFormatter(logging.Formatter(_FMT))
        console._studyplanner = True  # type: ignore[attr-defined]
        root.addHandler(console)
    for noisy in ("sqlalchemy.engine", "alembic.runtime.migration"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
    return logging.getLogger("studyplanner")


def install_excepthook(show_dialog=None) -> None:
    """Log every uncaught exception; optionally show `show_dialog(title, text)`."""
    log = logging.getLogger("studyplanner.crash")

    def handle(exc_type, exc, tb):
        global _in_hook
        if issubclass(exc_type, KeyboardInterrupt):
            sys.__excepthook__(exc_type, exc, tb)
            return
        log.critical("Uncaught exception", exc_info=(exc_type, exc, tb))
        if show_dialog and not _in_hook:
            _in_hook = True
            try:
                show_dialog("Unexpected error", f"{exc_type.__name__}: {exc}\n\nDetails were written to the log file.")
            except Exception:  # never let the handler itself crash
                log.exception("Error dialog failed")
            finally:
                _in_hook = False

    sys.excepthook = handle
    threading.excepthook = lambda a: handle(a.exc_type, a.exc_value, a.exc_traceback)
