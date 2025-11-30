"""Structured JSON logging middleware.

Implements FR-028: System MUST NOT log file contents, extracted text, or any patient information
Implements FR-028a: System MUST log requests with: timestamp, endpoint, HTTP method, response status, processing time
"""

import json
import logging
import time
from typing import Callable
from datetime import datetime, timezone

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response


class StructuredLogger:
    """JSON structured logger that excludes PHI."""

    def __init__(self, name: str = "med_asst_api"):
        self.logger = logging.getLogger(name)
        if not self.logger.handlers:
            handler = logging.StreamHandler()
            handler.setFormatter(logging.Formatter("%(message)s"))
            self.logger.addHandler(handler)
            self.logger.setLevel(logging.INFO)

    def log_request(
        self,
        method: str,
        path: str,
        status_code: int,
        duration_ms: float,
        client_ip: str | None = None,
    ) -> None:
        """Log request information in structured JSON format.

        IMPORTANT: Never log request/response bodies to protect PHI.
        """
        log_entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "type": "request",
            "method": method,
            "path": path,
            "status_code": status_code,
            "duration_ms": round(duration_ms, 2),
            "client_ip": client_ip or "unknown",
        }
        self.logger.info(json.dumps(log_entry))

    def log_event(self, event: str, **kwargs) -> None:
        """Log application events in structured JSON format.

        IMPORTANT: Caller must ensure no PHI is passed in kwargs.
        """
        log_entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "type": "event",
            "event": event,
            **kwargs,
        }
        self.logger.info(json.dumps(log_entry))

    def log_error(self, error: str, **kwargs) -> None:
        """Log errors in structured JSON format.

        IMPORTANT: Caller must ensure no PHI is passed in kwargs.
        """
        log_entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "type": "error",
            "error": error,
            **kwargs,
        }
        self.logger.error(json.dumps(log_entry))


# Global logger instance
structured_logger = StructuredLogger()


class LoggingMiddleware(BaseHTTPMiddleware):
    """Middleware for request/response logging.

    Logs: timestamp, endpoint, HTTP method, response status, processing time
    Does NOT log: request bodies, response bodies, headers with sensitive data
    """

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        start_time = time.time()

        # Get client IP (handle proxies)
        client_ip = request.client.host if request.client else None
        forwarded_for = request.headers.get("x-forwarded-for")
        if forwarded_for:
            client_ip = forwarded_for.split(",")[0].strip()

        # Process request
        response = await call_next(request)

        # Calculate duration
        duration_ms = (time.time() - start_time) * 1000

        # Log request (no body content logged)
        structured_logger.log_request(
            method=request.method,
            path=request.url.path,
            status_code=response.status_code,
            duration_ms=duration_ms,
            client_ip=client_ip,
        )

        return response
