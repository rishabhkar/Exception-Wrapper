"""
Exception wrapper utilities — drop this file into any Python project to get
structured exception logging that works with both the console and
OpenTelemetry / Grafana Loki.

Public API
----------
* ``install_global_exception_handlers(logger=…)``
    Monkey-patches ``sys.excepthook`` and ``threading.excepthook`` so that
    every uncaught exception is logged as a structured record.

* ``log_caught_exception(exc, logger=…)``
    Logs an already-caught exception with the same structured format used for uncaught errors.

* ``run_with_exception_logging(func, *a, rethrow=True, **kw)``
    Calls *func* inside a try/except; any exception is logged before
    (optionally) being re-raised.

* ``@exception_safe``
    Decorator version of ``run_with_exception_logging``.

Every log record carries an ``extra`` dict whose keys match the columns
listed in the README — OTel's ``LoggingHandler`` forwards them as
resource attributes so Grafana Loki can index them.
"""
from __future__ import annotations

import datetime
import functools
import logging
import os
import platform
import sys
import threading
import traceback as tb_module
from types import TracebackType
from typing import Any, Callable, Dict, Optional, Type

# ---------------------------------------------------------------------------
# Type aliases
# ---------------------------------------------------------------------------
_ExceptionHook = Callable[
    [Type[BaseException], BaseException, Optional[TracebackType]], Any
]
_ThreadHook = Callable[[threading.ExceptHookArgs], None]

# ---------------------------------------------------------------------------
# Module-level state
# ---------------------------------------------------------------------------
_default_logger = logging.getLogger("central_logging.exceptions")
_hook_installed = False
_previous_sys_hook: Optional[_ExceptionHook] = None
_previous_thread_hook: Optional[_ThreadHook] = None

# Width of the banner lines in the formatted output
_BANNER_WIDTH = 72

# Prevents infinite recursion if logging/exporting fails while handling an exception
_IN_EXCEPTION_LOGGER = False

# LogRecord attribute names that must not appear in `extra` (logging will raise KeyError)
# Ref: https://docs.python.org/3/library/logging.html#logrecord-attributes
_LOGRECORD_RESERVED = {
    "name",
    "msg",
    "args",
    "levelname",
    "levelno",
    "pathname",
    "filename",
    "module",
    "exc_info",
    "exc_text",
    "stack_info",
    "lineno",
    "funcName",
    "created",
    "msecs",
    "relativeCreated",
    "thread",
    "threadName",
    "processName",
    "process",
    "message",
}


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------
def _select_logger(logger: Optional[logging.Logger]) -> logging.Logger:
    return logger if logger is not None else _default_logger


def _safe_str(value: Any) -> str:
    """Best-effort string conversion that never raises."""
    try:
        return str(value)
    except Exception:
        try:
            return repr(value)
        except Exception:
            return "<unprintable>"


def _should_log_exception(exc: BaseException) -> bool:
    # KeyboardInterrupt is usually user-intentional; SystemExit can be intentional too.
    return not isinstance(exc, (KeyboardInterrupt, SystemExit))


def _extract_frames(tb: Optional[TracebackType]) -> list[Dict[str, Any]]:
    """Walk the traceback and return a list of structured frame dicts."""
    frames: list[Dict[str, Any]] = []
    if tb is None:
        return frames
    for frame_summary in tb_module.extract_tb(tb):
        frames.append({
            "file": frame_summary.filename,
            "short_file": os.path.basename(frame_summary.filename),
            "line_no": frame_summary.lineno,
            "function": frame_summary.name,
            "code": frame_summary.line or "",
        })
    return frames


def _build_exception_details(
    exc_type: Type[BaseException],
    exc: BaseException,
    tb: Optional[TracebackType],
    *,
    context_label: str = "",
    request_id: Optional[str] = None,
    job_id: Optional[str] = None,
    exit_status: int = 1,
) -> Dict[str, Any]:
    """Build a structured dict with all useful exception metadata."""

    raw_tb = "".join(tb_module.format_exception(exc_type, exc, tb))
    frames = _extract_frames(tb)

    # Origin file & line from the innermost frame
    script_name: Optional[str] = None
    line_number: Optional[int] = None
    if frames:
        script_name = frames[-1]["file"]
        line_number = frames[-1]["line_no"]

    return {
        "exception_type": exc_type.__qualname__,
        "message": _safe_str(exc),
        "script": script_name,
        "line": line_number,
        "context": context_label or None,
        "stack_trace": raw_tb.rstrip(),
        "frames": frames,
        "exit_status": int(exit_status),
        "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "host": platform.node(),
        "pid": int(os.getpid()),
        "python_version": platform.python_version(),
        "request_id": request_id,
        "job_id": job_id,
    }


def _format_details(details: Dict[str, Any]) -> str:
    """Return a human-readable, clearly structured representation.

    The traceback is parsed into individual frames and displayed as a
    numbered call chain with short filenames, line numbers, function
    names, and the offending source line — easy to scan at a glance in
    any terminal, log viewer, or Grafana panel.
    """
    sep = "=" * _BANNER_WIDTH
    thin = "-" * _BANNER_WIDTH

    script = details.get("script") or "<unknown>"
    line = details.get("line")
    script_loc = f"{os.path.basename(script)}:{line if line is not None else '?'}"

    lines: list[str] = [
        "",
        sep,
        f"  EXCEPTION  : {details.get('exception_type')}: {details.get('message')}",
        f"  ORIGIN     : {script_loc}",
    ]

    if details.get("context"):
        lines.append(f"  CONTEXT    : {details['context']}")
    if details.get("exit_status") is not None:
        lines.append(f"  EXIT STATUS: {details['exit_status']}")

    lines += [
        f"  TIMESTAMP  : {details.get('timestamp')}",
        f"  HOST       : {details.get('host')}",
        f"  PID        : {details.get('pid')}",
        f"  PYTHON     : {details.get('python_version')}",
    ]

    if details.get("request_id"):
        lines.append(f"  REQUEST ID : {details['request_id']}")
    if details.get("job_id"):
        lines.append(f"  JOB ID     : {details['job_id']}")

    lines.append(thin)

    # --- Structured call chain ---
    frames: list[Dict[str, Any]] = details.get("frames") or []
    if frames:
        lines.append("  CALL CHAIN (most recent call last):")
        lines.append("")
        for i, frame in enumerate(frames, start=1):
            short = frame.get("short_file") or os.path.basename(frame.get("file", "?"))
            func = frame.get("function", "?")
            line_no = frame.get("line_no", "?")
            code = frame.get("code", "").strip()
            marker = ">>>" if i == len(frames) else "   "

            lines.append(f"  {marker} [{i}] {short}:{line_no} in {func}()")
            if code:
                lines.append(f"          {code}")
            lines.append("")
    else:
        lines.append("  <no traceback available>")
        lines.append("")

    # --- Full file path for the crash site (the last frame) ---
    if frames:
        crash = frames[-1]
        lines.append(f"  FULL PATH  : {crash.get('file', '?')}:{crash.get('line_no', '?')}")
        lines.append("")

    lines.append(sep)
    return "\n".join(lines)


def _log_exception(
    logger: logging.Logger,
    details: Dict[str, Any],
    *,
    exc_info: Optional[tuple[Type[BaseException], BaseException, Optional[TracebackType]]] = None,
) -> None:
    """Emit a single ERROR log record with a pretty message + structured attrs.

    The pretty message is meant for console readability.
    The structured attrs (via `extra=`) are meant for OTel -> Loki indexing.
    """
    global _IN_EXCEPTION_LOGGER

    # If logging itself fails while we're logging an exception, avoid recursion.
    if _IN_EXCEPTION_LOGGER:
        try:
            sys.stderr.write(_format_details(details) + "\n")
        except Exception:
            pass
        return

    import json as _json  # local import to keep module-level imports clean

    # Build safe `extra` attributes.
    safe_extra: Dict[str, Any] = {}

    # Provide a single JSON blob for log viewers (Grafana/Loki) to render nicely.
    # This avoids the "wall of attributes" effect while keeping individual keys for indexing.
    try:
        safe_extra["exception.json"] = _json.dumps(details, default=str)
    except Exception:
        # If anything in details isn't serializable, skip the blob.
        pass

    for k, v in details.items():
        # 'frames' is a list of dicts — serialize to JSON string for Loki.
        if k == "frames":
            safe_extra["exception.frames"] = _json.dumps(v, default=str)
        # Avoid LogRecord collisions; namespace exception-specific keys.
        elif k in _LOGRECORD_RESERVED or k in {"message", "stack_trace"}:
            safe_extra[f"exception.{k}"] = v
        else:
            safe_extra[k] = v

    try:
        _IN_EXCEPTION_LOGGER = True
        logger.error(_format_details(details), extra=safe_extra, exc_info=exc_info)
    except Exception:
        # Fall back to stderr so we still see something.
        try:
            sys.stderr.write(_format_details(details) + "\n")
        except Exception:
            pass
    finally:
        _IN_EXCEPTION_LOGGER = False


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------
def install_global_exception_handlers(
    *,
    logger: Optional[logging.Logger] = None,
    propagate_previous_hooks: bool = False,
) -> None:
    """Monkey-patch ``sys.excepthook`` (and ``threading.excepthook`` on
    Python ≥ 3.8) so that every uncaught exception is logged through
    *logger* with full structured metadata.
    """
    global _hook_installed, _previous_sys_hook, _previous_thread_hook

    selected = _select_logger(logger)
    _previous_sys_hook = sys.excepthook

    def _sys_hook(
        exc_type: Type[BaseException],
        exc: BaseException,
        tb: Optional[TracebackType],
    ) -> None:
        if _should_log_exception(exc):
            details = _build_exception_details(
                exc_type,
                exc,
                tb,
                context_label="Uncaught exception (main thread)",
                exit_status=1,
            )
            _log_exception(selected, details, exc_info=(exc_type, exc, tb))

        if propagate_previous_hooks and _previous_sys_hook is not None:
            _previous_sys_hook(exc_type, exc, tb)

    sys.excepthook = _sys_hook

    if hasattr(threading, "excepthook"):
        _previous_thread_hook = threading.excepthook  # type: ignore[assignment]

        def _thread_hook(args: threading.ExceptHookArgs) -> None:
            if (
                args.exc_type is not None
                and args.exc_value is not None
                and _should_log_exception(args.exc_value)
            ):
                thread_name = args.thread.name if args.thread else "unknown"
                details = _build_exception_details(
                    args.exc_type,
                    args.exc_value,
                    args.exc_traceback,
                    context_label=f"Uncaught exception (thread={thread_name})",
                    exit_status=1,
                )
                _log_exception(
                    selected,
                    details,
                    exc_info=(args.exc_type, args.exc_value, args.exc_traceback),
                )

            if propagate_previous_hooks and _previous_thread_hook is not None:
                _previous_thread_hook(args)

        threading.excepthook = _thread_hook  # type: ignore[assignment]

    _hook_installed = True


def log_caught_exception(
    exc: BaseException,
    *,
    logger: Optional[logging.Logger] = None,
    context_label: str = "",
    request_id: Optional[str] = None,
    job_id: Optional[str] = None,
    exit_status: int = 0,
) -> None:
    """Log an exception that has already been caught, preserving its traceback."""
    if not _should_log_exception(exc):
        return

    selected = _select_logger(logger)
    details = _build_exception_details(
        type(exc),
        exc,
        exc.__traceback__,
        context_label=context_label or "Caught exception",
        request_id=request_id,
        job_id=job_id,
        exit_status=exit_status,
    )
    _log_exception(selected, details, exc_info=(type(exc), exc, exc.__traceback__))


def run_with_exception_logging(
    func: Callable[..., Any],
    *args: Any,
    logger: Optional[logging.Logger] = None,
    rethrow: bool = True,
    context_label: str = "",
    request_id: Optional[str] = None,
    job_id: Optional[str] = None,
    **kwargs: Any,
) -> Any:
    r"""Call *func(\*args, \*\*kwargs)* and log any exception it raises.

    Parameters
    ----------
    rethrow : bool
        If ``True`` (default) the exception is re-raised after logging.
        ``exit_status`` is set to ``1`` when re-raised, ``0`` when swallowed.
    context_label : str
        A human-readable label describing where/why *func* was called.
    request_id / job_id : str | None
        Optional correlation IDs forwarded into the structured log.
    """
    selected = _select_logger(logger)
    try:
        return func(*args, **kwargs)
    except Exception as exc:
        if _should_log_exception(exc):
            exit_status = 1 if rethrow else 0
            details = _build_exception_details(
                type(exc),
                exc,
                exc.__traceback__,
                context_label=(
                    context_label
                    or f"Exception raised inside {getattr(func, '__qualname__', repr(func))}"
                ),
                request_id=request_id,
                job_id=job_id,
                exit_status=exit_status,
            )
            _log_exception(
                selected,
                details,
                exc_info=(type(exc), exc, exc.__traceback__),
            )

        if rethrow:
            raise


def exception_safe(
    _func: Optional[Callable[..., Any]] = None,
    *,
    logger: Optional[logging.Logger] = None,
    rethrow: bool = True,
    context_label: str = "",
    request_id: Optional[str] = None,
    job_id: Optional[str] = None,
) -> Any:
    """Decorator that wraps a function with :func:`run_with_exception_logging`.

    Can be used with or without arguments::

        @exception_safe
        def risky(): ...

        @exception_safe(rethrow=False, context_label="nightly job")
        def also_risky(): ...
    """

    def _decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
        @functools.wraps(fn)
        def _wrapper(*args: Any, **kwargs: Any) -> Any:
            return run_with_exception_logging(
                fn,
                *args,
                logger=logger,
                rethrow=rethrow,
                context_label=context_label or fn.__qualname__,
                request_id=request_id,
                job_id=job_id,
                **kwargs,
            )

        return _wrapper

    if _func is not None:
        # Called as @exception_safe without parentheses
        return _decorator(_func)
    return _decorator
