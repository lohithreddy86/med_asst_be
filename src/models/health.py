"""Health check response model.

Model for system health monitoring per data-model.md.
"""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    """Response model for health check endpoint.

    Per FR-021, FR-021a: Reports service status, model readiness,
    GPU availability, and Ollama connectivity.
    """

    status: str = Field(
        ...,
        description="Overall service status: 'healthy' or 'degraded'",
    )
    timestamp: datetime = Field(
        ...,
        description="When health check was performed (UTC)",
    )
    version: str = Field(
        ...,
        description="API version",
    )
    model_loaded: bool = Field(
        ...,
        description="Whether OCR model is ready",
    )
    gpu_available: bool = Field(
        ...,
        description="Whether GPU is accessible",
    )
    ollama_available: bool = Field(
        ...,
        description="Whether Ollama service is accessible",
    )
    gpu_memory_used: Optional[str] = Field(
        default=None,
        description="GPU memory usage (e.g., '15.2GB')",
    )
    gpu_memory_total: Optional[str] = Field(
        default=None,
        description="Total GPU memory (e.g., '49.1GB')",
    )

    class Config:
        json_encoders = {datetime: lambda v: v.isoformat()}
