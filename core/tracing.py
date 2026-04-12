"""
MedFlow AI - Distributed Tracing
=================================
Provides context-vars based trace IDs injected into A2A messages and API calls
to connect distributed asynchronous workflows in the logs.
"""

import contextvars
import uuid
import logging

_trace_id_ctx_var: contextvars.ContextVar[str] = contextvars.ContextVar(
    "trace_id", default="UNKNOWN_TRACE"
)

def set_trace_id(trace_id: str = None) -> str:
    """Initialize a new trace ID in the current execution context."""
    if not trace_id:
        trace_id = str(uuid.uuid4())
    _trace_id_ctx_var.set(trace_id)
    return trace_id

def get_trace_id() -> str:
    """Retrieve the active trace ID from the execution context."""
    return _trace_id_ctx_var.get()

class TraceFilter(logging.Filter):
    """Logging filter to inject trace_id into log records automatically."""
    def filter(self, record: logging.LogRecord) -> bool:
        record.trace_id = get_trace_id()
        return True

def configure_trace_logging() -> None:
    """Attach the TraceFilter to all root logger handlers and format strings."""
    logger = logging.getLogger()
    trace_filter = TraceFilter()
    
    # Update handlers formatter to include trace_id
    formatter = logging.Formatter(
        "%(asctime)s │ %(levelname)-7s │ [%(trace_id)s] %(name)s │ %(message)s"
    )
    
    for handler in logger.handlers:
        handler.addFilter(trace_filter)
        handler.setFormatter(formatter)
