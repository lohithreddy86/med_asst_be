"""FastAPI application entry point.

Medical Document OCR Backend API for PDF upload, text extraction via OCR,
and AI-powered summarization.
"""

from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI

from src.config import settings
from src.api.errors import register_exception_handlers
from src.api.middleware.cors import setup_cors
from src.api.middleware.rate_limit import setup_rate_limiting
from src.api.middleware.logging import LoggingMiddleware, structured_logger
from src.services.storage import storage_service
from src.services.ocr_service import ocr_service
from src.api.routes import upload, ocr, summarize, health, pdf
from src.services.summarizer import summarizer_service


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application lifespan context manager.

    Handles startup and shutdown tasks:
    - Startup: Initialize storage, load OCR model
    - Shutdown: Cleanup resources

    Per spec: OCR model loads at startup, not per-request.
    """
    # Startup
    structured_logger.log_event("Application starting")

    # Start TTL cleanup background task (FR-024)
    await storage_service.start_cleanup_task()

    # Load OCR model (may take several seconds)
    ocr_service.load_model()

    structured_logger.log_event("Application started")

    yield

    # Shutdown
    structured_logger.log_event("Application shutting down")

    # Stop cleanup task
    await storage_service.stop_cleanup_task()

    # Release OCR model resources
    ocr_service.unload_model()

    # Close summarizer client
    await summarizer_service.close()


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    app = FastAPI(
        title="Medical Document OCR API",
        description="API for PDF upload, text extraction via OCR, and AI-powered summarization",
        version="1.0.0",
        lifespan=lifespan,
    )

    # Setup middleware (order matters - last added is first executed)
    setup_cors(app)
    setup_rate_limiting(app)
    app.add_middleware(LoggingMiddleware)

    # Register exception handlers
    register_exception_handlers(app)

    # Register routes
    app.include_router(upload.router)
    app.include_router(ocr.router)
    app.include_router(summarize.router)
    app.include_router(health.router)
    app.include_router(pdf.router)

    return app


# Create application instance
app = create_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "src.main:app",
        host=settings.host,
        port=settings.port,
        reload=True,
    )
