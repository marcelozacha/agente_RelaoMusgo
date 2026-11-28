
# observability.py

import json
import uuid
import time
from datetime import datetime, timezone
from pathlib import Path
from contextvars import ContextVar
from threading import Lock

TRACE_DIR = Path("traces")
TRACE_FILE = TRACE_DIR / "phoenix_traces.jsonl"

TRACE_DIR.mkdir(parents=True, exist_ok=True)

_current_trace = ContextVar("current_trace", default=None)
_current_parent = ContextVar("current_parent", default=None)
_current_thread = ContextVar("current_thread", default=None)

_write_lock = Lock()
_span_lock = Lock()
_span_starts = {}


# =========================================================
# SENSITIVE DATA SANITIZATION
# =========================================================

_SENSITIVE_KEYS = {
    "api_key",
    "apikey",
    "authorization",
    "password",
    "passwd",
    "secret",
    "client_secret",
    "access_token",
    "refresh_token",
    "auth_token",
    "credential",
    "credentials",
    "cookie",
}


def _is_sensitive_key(key):
    key = str(key).lower()

    if key in _SENSITIVE_KEYS:
        return True

    # Preserve token usage metrics, redact actual credentials.
    if key in {
        "input_tokens",
        "output_tokens",
        "total_tokens",
        "prompt_tokens",
        "completion_tokens",
        "token_count",
        "tokens_used",
    }:
        return False

    return any(
        sensitive in key
        for sensitive in (
            "api_key",
            "apikey",
            "password",
            "passwd",
            "secret",
            "authorization",
            "access_token",
            "refresh_token",
            "client_secret",
        )
    )


def _sanitize(data):
    """
    Redacts secrets recursively while preserving token metrics.
    """

    if isinstance(data, dict):
        sanitized = {}

        for key, value in data.items():

            if _is_sensitive_key(key):
                sanitized[key] = "***REDACTED***"

            else:
                sanitized[key] = _sanitize(value)

        return sanitized

    if isinstance(data, list):
        return [_sanitize(item) for item in data]

    if isinstance(data, tuple):
        return [_sanitize(item) for item in data]

    return data


# =========================================================
# HELPERS
# =========================================================

def now_utc():
    return datetime.now(timezone.utc).isoformat()


def new_id():
    return str(uuid.uuid4())


def _write_record(record):
    """
    Writes one JSON record per line.
    """

    sanitized_record = _sanitize(record)

    with _write_lock:
        with TRACE_FILE.open("a", encoding="utf-8") as f:
            f.write(
                json.dumps(
                    sanitized_record,
                    ensure_ascii=False,
                    default=str,
                )
                + "\n"
            )


def _base_record(
    event,
    span_id=None,
    parent_span_id=None,
    attributes=None,
):
    return {
        "timestamp": now_utc(),
        "trace_id": _current_trace.get(),
        "span_id": span_id or new_id(),
        "parent_span_id": (
            parent_span_id
            if parent_span_id is not None
            else _current_parent.get()
        ),
        "event": event,
        "thread_id": _current_thread.get(),
        "attributes": _sanitize(attributes or {}),
    }


# =========================================================
# TRACE
# =========================================================

def start_trace(thread_id: str):
    trace_id = new_id()
    root_span_id = new_id()

    _current_trace.set(trace_id)
    _current_parent.set(root_span_id)
    _current_thread.set(thread_id)

    with _span_lock:
        _span_starts[root_span_id] = time.perf_counter()

    log_event(
        event="trace.started",
        span_id=root_span_id,
        parent_span_id=None,
        attributes={
            "thread_id": thread_id,
            "agent": "relao_musgo",
        },
    )

    return trace_id, root_span_id


def finish_trace(
    root_span_id: str,
    status: str = "success",
    attributes: dict = None,
):
    with _span_lock:
        started = _span_starts.pop(root_span_id, None)

    duration_ms = (
        round((time.perf_counter() - started) * 1000, 2)
        if started is not None
        else None
    )

    log_event(
        event="trace.finished",
        span_id=root_span_id,
        parent_span_id=None,
        attributes={
            "status": status,
            "duration_ms": duration_ms,
            **(attributes or {}),
        },
    )

    _current_trace.set(None)
    _current_parent.set(None)
    _current_thread.set(None)


# =========================================================
# EVENT LOGGER
# =========================================================

def log_event(
    event: str,
    span_id: str = None,
    parent_span_id: str = None,
    attributes: dict = None,
):
    if not _current_trace.get():
        return

    record = _base_record(
        event=event,
        span_id=span_id,
        parent_span_id=parent_span_id,
        attributes=attributes,
    )

    _write_record(record)


# =========================================================
# SPANS
# =========================================================

def start_span(name: str, attributes: dict = None):
    span_id = new_id()

    with _span_lock:
        _span_starts[span_id] = time.perf_counter()

    log_event(
        event="span.started",
        span_id=span_id,
        attributes={
            "name": name,
            **(attributes or {}),
        },
    )

    return span_id


def end_span(
    span_id: str,
    name: str,
    attributes: dict = None,
):
    with _span_lock:
        started = _span_starts.pop(span_id, None)

    duration_ms = (
        round((time.perf_counter() - started) * 1000, 2)
        if started is not None
        else None
    )

    log_event(
        event="span.finished",
        span_id=span_id,
        attributes={
            "name": name,
            "duration_ms": duration_ms,
            **(attributes or {}),
        },
    )


# =========================================================
# TOOL TRACING
# =========================================================

def trace_tool_start(
    tool_name: str,
    tool_input: dict,
):
    span_id = start_span(
        name=f"tool.{tool_name}",
        attributes={
            "tool_name": tool_name,
            "input": tool_input,
        },
    )

    log_event(
        event="tool.started",
        span_id=span_id,
        attributes={
            "tool_name": tool_name,
            "input": tool_input,
        },
    )

    return span_id


def trace_tool_end(
    span_id: str,
    tool_name: str,
    output: str,
    status: str = "success",
):
    output_text = str(output)[:5000]

    end_span(
        span_id=span_id,
        name=f"tool.{tool_name}",
        attributes={
            "tool_name": tool_name,
            "status": status,
            "output": output_text,
        },
    )

    log_event(
        event="tool.finished",
        span_id=span_id,
        attributes={
            "tool_name": tool_name,
            "status": status,
            "output": output_text,
        },
    )
