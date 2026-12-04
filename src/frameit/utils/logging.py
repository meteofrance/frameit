# Copyright 2026 Clément Soufflet, Météo-France
# Licensed under the Apache License, Version 2.0
# See LICENSE file or http://www.apache.org/licenses/LICENSE-2.0

from __future__ import annotations

import logging
import sys
import warnings
from contextlib import contextmanager, suppress
from datetime import datetime
from pathlib import Path

from frameit.utils.diagnostics import tag_error
from frameit.utils.run_progress import QuietProgress as _QuietProgress  # noqa: F401

_DEFAULT_THIRD_PARTY_LEVELS: dict[str, int] = {
    "pyproj": logging.WARNING,
    "xesmf": logging.WARNING,
    "xesmf.backend": logging.WARNING,
    "urllib3": logging.WARNING,
    "xarray": logging.WARNING,
    "dask": logging.WARNING,
}


class FrameitFormatter(logging.Formatter):
    """Compact ordinary records, with source locations available in DEBUG."""

    def __init__(self, *, debug: bool = False, timestamp: bool = False):
        prefix = "%(asctime)s | " if timestamp else ""
        source = "%(name)s:%(lineno)d | " if debug else ""
        super().__init__(prefix + "%(levelname)-7s | " + source + "%(message)s",
                         datefmt="%Y-%m-%d %H:%M:%S")

    def format(self, record: logging.LogRecord) -> str:
        # Legacy multiline/tabbed messages become aligned, readable continuations.
        rendered = super().format(record).expandtabs(2)
        return rendered.replace("\n", "\n          ")


def configure_warnings(level: str = "INFO") -> None:
    """
    Configure Python warning filters for the active log level.

    DEBUG retains dependency diagnostics. Otherwise suppress only known
    non-actionable performance hints and xarray default-change notices.

    Parameters
    ----------
    level : str, optional
        Active log level string (e.g. "INFO", "DEBUG"). Default "INFO".
    """
    # In DEBUG mode, keep warnings visible
    if str(level).upper() == "DEBUG":
        return

    warnings.filterwarnings(
        "ignore",
        message=r"Input array is not (C|F)_CONTIGUOUS\. Will affect performance\.",
        category=UserWarning,
        module=r"xesmf\..*",
    )
    # xarray uses stacklevel to attribute these warnings to application code,
    # so match the specific message rather than the emitting module.
    warnings.filterwarnings(
        "ignore",
        message=r"The default value of (?:join|compat|coords|data_vars) will change from .*",
        category=FutureWarning,
    )
    warnings.filterwarnings(
        "ignore",
        message=(r"In a future version of xarray the default value for "
                 r"(?:join|compat|coords|data_vars) will change from .*"),
        category=FutureWarning,
    )


def configure_third_party_loggers(levels: dict[str, int] | None = None) -> None:
    """
    Set log levels for noisy third-party libraries.

    Only the named loggers are affected; FrameIt loggers are left unchanged.

    Parameters
    ----------
    levels : dict[str, int] or None, optional
        Mapping of logger name to :mod:`logging` level constant.  When None,
        :data:`_DEFAULT_THIRD_PARTY_LEVELS` is used.
    """
    levels = dict(_DEFAULT_THIRD_PARTY_LEVELS) if levels is None else levels
    for name, lvl in levels.items():
        logging.getLogger(name).setLevel(lvl)


def _sanitize_filename_token(token: str) -> str:
    allowed = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._-")
    token = str(token).strip()
    return "".join(ch if ch in allowed else "_" for ch in token)


def validate_log_directory(output_dir):
    """Reject an invalid destination before replacing any previous run records."""
    from frameit.utils.output_paths import OutputPaths

    directory = OutputPaths(Path(output_dir)).logs
    if directory.is_symlink():
        raise tag_error(ValueError(f"Log directory contains a symlink: {directory}"), "E1805")
    if directory.exists() and not directory.is_dir():
        raise tag_error(ValueError(f"Log destination is not a directory: {directory}"), "E1805")
    return directory


def report_journal_error(handler):
    if not getattr(handler, "_journal_error_reported", False):
        handler._journal_error_reported = True
        path = getattr(handler, "baseFilename",
                       getattr(getattr(handler, "stream", None), "name", "unknown"))
        with suppress(Exception):
            print(f"FrameIt: unable to write or close {path}; journal may be incomplete.",
                  file=sys.stderr)


class JournalStreamHandler(logging.StreamHandler):
    def handleError(self, record):
        report_journal_error(self)


class JournalFileHandler(logging.FileHandler):
    def handleError(self, record):
        report_journal_error(self)


def _exclusive_run_log(output_dir, simu_name=None, date_fmt="%m%dT%H%M"):
    """Open a new owned log without following an occupied filename or log directory."""
    directory = validate_log_directory(output_dir)
    directory.mkdir(parents=True, exist_ok=True)
    date_tag = datetime.now().strftime(date_fmt)
    name_tag = _sanitize_filename_token(simu_name) if simu_name else "frameit"
    stem = f"{name_tag}_{date_tag}"
    attempt = 0
    while True:
        suffix = f".{attempt}" if attempt else ""
        path = directory / f"{stem}{suffix}.log"
        try:
            return path.absolute(), JournalFileHandler(
                path, mode="x", encoding="utf-8", errors="backslashreplace")
        except FileExistsError:
            # Never append through an occupied path, including an input-file alias.
            attempt += 1


def setup_frameit_logging(
    output_dir: str | Path,
    *,
    level: str = "INFO",
    simu_name: str | None = None,
    date_fmt: str = "%m%dT%H%M",
) -> Path:
    """
    Configure the "frameit" root logger with a console handler and a log file.

    Removes any existing handlers before attaching new ones, so this function
    is safe to call multiple times (e.g. after overriding the log level).
    Also calls :func:`configure_third_party_loggers` and
    :func:`configure_warnings`.

    Parameters
    ----------
    output_dir : str or Path
        Run root; the log file is created in its ``logs`` subdirectory.
    level : str, optional
        Log level string for both handlers (e.g. "INFO", "DEBUG"). Default "INFO".
    simu_name : str or None, optional
        Prefix for the log file name.  Sanitized to ASCII-safe characters.
        Defaults to "frameit" when None.
    date_fmt : str, optional
        :func:`datetime.strftime` format for the timestamp in the file name.
        Default "%m%dT%H%M".

    Returns
    -------
    Path
        Absolute path of the log file that was created.
    """
    log_path, fh = _exclusive_run_log(output_dir, simu_name, date_fmt)

    logger = logging.getLogger("frameit")
    logger.setLevel(level)
    logger.propagate = False

    for h in list(logger.handlers):
        logger.removeHandler(h)
        h.close()

    debug = str(level).upper() == "DEBUG"

    sh = logging.StreamHandler()
    sh.setLevel(level)
    sh.setFormatter(FrameitFormatter(debug=debug))

    fh.setLevel(level)
    fh.setFormatter(FrameitFormatter(debug=debug, timestamp=True))

    logger.addHandler(sh)
    logger.addHandler(fh)

    configure_third_party_loggers()
    configure_warnings(level)

    return log_path


@contextmanager
def frameit_logging_scope(output_dir, *, level="INFO", simu_name=None):
    """Own handlers; ``None`` provides early stderr without creating run paths."""
    logger = logging.getLogger("frameit")
    previous = list(logger.handlers)
    previous_level, previous_propagate = logger.level, logger.propagate
    third_party_levels = {
        name: logging.getLogger(name).level for name in _DEFAULT_THIRD_PARTY_LEVELS
    }
    for handler in previous:
        logger.removeHandler(handler)
    try:
        with warnings.catch_warnings():
            if output_dir is None:
                logger.setLevel(level)
                logger.propagate = False
                handler = logging.StreamHandler()
                handler.setLevel(level)
                handler.setFormatter(FrameitFormatter(debug=str(level).upper() == "DEBUG"))
                logger.addHandler(handler)
                log_path = None
            else:
                log_path = setup_frameit_logging(output_dir, level=level, simu_name=simu_name)
            warnings.showwarning = route_warning
            yield log_path
    finally:
        owned = list(logger.handlers)
        try:
            for handler in owned:
                logger.removeHandler(handler)
            for handler in owned:
                try:
                    handler.close()
                except Exception:
                    report_journal_error(handler)
        finally:
            logger.handlers[:] = previous
            logger.setLevel(previous_level)
            logger.propagate = previous_propagate
            for name, saved_level in third_party_levels.items():
                logging.getLogger(name).setLevel(saved_level)


def route_warning(message, category, filename, lineno, file=None, line=None):
    if file is not None:
        file.write(warnings.formatwarning(message, category, filename, lineno, line))
        return
    logging.getLogger("frameit.warnings").warning("%s: %s", category.__name__, message)
