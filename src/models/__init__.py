"""Pydantic models for request/response validation."""

from pydantic import BaseModel


class ErrorResponse(BaseModel):
    """Standardized error response format per FR-025."""

    error: str


# Export all models
__all__ = ["ErrorResponse"]
