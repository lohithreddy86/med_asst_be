"""Summarize endpoint for AI-powered text summarization.

Implements:
- FR-016: Accept array of text strings for summarization
- FR-016a: Reject requests exceeding 50,000 characters
- FR-017: Filter empty strings before processing
- FR-018: Medical-focused summarization
- FR-019: Adaptive summary length
- FR-020: Include timestamp and model version
- FR-020a: Return 503 if Ollama unavailable
"""

from fastapi import APIRouter, HTTPException, Request

from src.api.middleware.rate_limit import limiter, get_rate_limit_summarize
from src.services.summarizer import summarizer_service, SummarizerError
from src.models.summary import SummarizeRequest, SummarizeResponse
from src.api.middleware.logging import structured_logger


router = APIRouter(prefix="/api", tags=["summarize"])


@router.post(
    "/summarize",
    response_model=SummarizeResponse,
    responses={
        400: {"description": "Invalid request"},
        429: {"description": "Rate limit exceeded"},
        503: {"description": "Summarization service unavailable"},
    },
)
@limiter.limit(get_rate_limit_summarize)
async def summarize(request: Request, body: SummarizeRequest) -> SummarizeResponse:
    """Generate an AI-powered summary of provided texts.

    Accepts an array of text strings and returns a medical-focused summary.

    Args:
        request: FastAPI request (for rate limiting)
        body: SummarizeRequest with texts array

    Returns:
        SummarizeResponse with summary, timestamp, and model version

    Raises:
        HTTPException 400: If input validation fails
        HTTPException 503: If summarization service is unavailable
    """
    # Check total input length (FR-016a)
    total_length = sum(len(text) for text in body.texts)
    if total_length > 50000:
        raise HTTPException(
            status_code=400,
            detail="Input text exceeds maximum length of 50,000 characters",
        )

    # Call summarizer service
    try:
        result = await summarizer_service.summarize(body.texts)
    except SummarizerError as e:
        error_msg = str(e)
        if "unavailable" in error_msg.lower():
            raise HTTPException(status_code=503, detail=error_msg)
        elif "exceeds maximum" in error_msg.lower():
            raise HTTPException(status_code=400, detail=error_msg)
        else:
            structured_logger.log_error(
                "Summarization failed",
                error_message=error_msg,
            )
            raise HTTPException(
                status_code=503,
                detail="Summarization service temporarily unavailable",
            )

    structured_logger.log_event(
        "Summarization completed",
        input_texts_count=len(body.texts),
        summary_length=len(result["summary"]),
    )

    return SummarizeResponse(
        summary=result["summary"],
        timestamp=result["timestamp"],
        model_version=result["model_version"],
    )
