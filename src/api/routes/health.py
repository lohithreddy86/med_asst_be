"""Health check endpoint.

Implements:
- FR-021: Provide health check endpoint reporting service status
- FR-021a: Report Ollama service connectivity status
"""

from datetime import datetime, timezone

from fastapi import APIRouter

from src.models.health import HealthResponse
from src.services.ocr_service import ocr_service
from src.services.summarizer import summarizer_service


router = APIRouter(prefix="/api", tags=["health"])


@router.get(
    "/health",
    response_model=HealthResponse,
    responses={
        200: {"description": "Health check successful"},
    },
)
async def health_check() -> HealthResponse:
    """Check system health and service status.

    Returns status of:
    - OCR model loading
    - GPU availability and memory
    - Ollama service connectivity

    No rate limiting applied per spec.

    Returns:
        HealthResponse with full system status
    """
    # Get OCR model status
    model_loaded = ocr_service.is_model_loaded

    # Get GPU info
    gpu_info = ocr_service.get_gpu_info()
    gpu_available = gpu_info.get("gpu_available", False)
    gpu_memory_used = gpu_info.get("gpu_memory_used")
    gpu_memory_total = gpu_info.get("gpu_memory_total")

    # Check Ollama availability (FR-021a)
    ollama_available = await summarizer_service.check_availability()

    # Determine overall status
    # System is healthy if OCR model is loaded
    # System is degraded if model not loaded or services unavailable
    if model_loaded:
        status = "healthy"
    else:
        status = "degraded"

    return HealthResponse(
        status=status,
        timestamp=datetime.now(timezone.utc),
        version="1.0.0",
        model_loaded=model_loaded,
        gpu_available=gpu_available,
        ollama_available=ollama_available,
        gpu_memory_used=gpu_memory_used,
        gpu_memory_total=gpu_memory_total,
    )
