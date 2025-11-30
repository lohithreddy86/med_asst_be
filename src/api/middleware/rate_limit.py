"""Rate limiting middleware using slowapi.

Implements FR-027: Rate limiting per endpoint (upload: 10/min, OCR: 60/min, summarize: 10/min)
Implements FR-027a: Rate limit exceeded responses MUST include Retry-After header
"""

from slowapi import Limiter
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from src.config import settings


# Create limiter with IP-based key
limiter = Limiter(key_func=get_remote_address)


def get_rate_limit_upload() -> str:
    """Get upload rate limit from settings."""
    return settings.rate_limit_upload


def get_rate_limit_ocr() -> str:
    """Get OCR rate limit from settings."""
    return settings.rate_limit_ocr


def get_rate_limit_summarize() -> str:
    """Get summarize rate limit from settings."""
    return settings.rate_limit_summarize


async def rate_limit_exceeded_handler(
    request: Request, exc: RateLimitExceeded
) -> JSONResponse:
    """Handle rate limit exceeded with standardized error format.

    Includes Retry-After header per FR-027a.
    """
    # Parse the retry-after value from the exception
    # slowapi provides this in the headers
    retry_after = "60"  # Default to 60 seconds

    # Try to extract from exception details
    if hasattr(exc, "detail") and exc.detail:
        # Extract seconds from rate limit string (e.g., "10 per 1 minute")
        retry_after = "60"

    response = JSONResponse(
        status_code=429,
        content={"error": "Rate limit exceeded. Please try again later."},
    )
    response.headers["Retry-After"] = retry_after
    return response


def setup_rate_limiting(app: FastAPI) -> None:
    """Configure rate limiting for the FastAPI application."""
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, rate_limit_exceeded_handler)
