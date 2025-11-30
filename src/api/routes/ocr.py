"""OCR endpoint for text extraction from PDF regions.

Implements:
- FR-008: Accept OCR requests with document identifier, page, and region
- FR-009: Validate page number within document range
- FR-010: Validate normalized coordinates (0-1)
- FR-011: Validate region bounds
- FR-014: Return extracted text
- FR-015: Return unique identifier for each OCR result
"""

import uuid

from fastapi import APIRouter, HTTPException, Request

from src.api.middleware.rate_limit import limiter, get_rate_limit_ocr
from src.services.storage import storage_service, StorageError
from src.services.pdf_processor import pdf_processor, PDFProcessingError
from src.services.ocr_service import ocr_service, OCRServiceError
from src.models.ocr import SnipRequest, SnipResponse
from src.api.middleware.logging import structured_logger


router = APIRouter(prefix="/api", tags=["ocr"])


@router.post(
    "/snip-crop",
    response_model=SnipResponse,
    responses={
        400: {"description": "Validation error"},
        404: {"description": "Document not found"},
        429: {"description": "Rate limit exceeded"},
        503: {"description": "OCR service unavailable"},
    },
)
@limiter.limit(get_rate_limit_ocr)
async def snip_crop(request: Request, body: SnipRequest) -> SnipResponse:
    """Extract text from a rectangular region of a PDF page.

    Performs OCR on the specified region and returns extracted text.

    Args:
        request: FastAPI request (for rate limiting)
        body: SnipRequest with pdf_id, page number, and region coordinates

    Returns:
        SnipResponse with extracted text and result ID

    Raises:
        HTTPException 400: If request validation fails
        HTTPException 404: If document not found
        HTTPException 503: If OCR service is unavailable
    """
    # Check OCR service availability (NFR-007)
    if not ocr_service.is_model_loaded:
        raise HTTPException(
            status_code=503,
            detail="OCR service unavailable. Model not loaded.",
        )

    # Get document from storage (FR-008)
    try:
        document = await storage_service.get_document(body.pdf_id)
    except StorageError:
        raise HTTPException(
            status_code=503,
            detail="Storage service temporarily unavailable",
        )

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="PDF not found",
        )

    # Validate page number (FR-009)
    if body.page < 1 or body.page > document.page_count:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid page number: {body.page}. Document has {document.page_count} pages.",
        )

    # Render PDF page to image (FR-012)
    try:
        page_image = pdf_processor.render_page(
            pdf_path=storage_service.get_file_path(body.pdf_id),
            page_number=body.page,
        )
    except PDFProcessingError as e:
        raise HTTPException(status_code=500, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    # Perform OCR on region (FR-013, FR-014)
    try:
        rect_dict = {
            "x": body.rect.x,
            "y": body.rect.y,
            "width": body.rect.width,
            "height": body.rect.height,
        }
        extracted_text = await ocr_service.extract_text(
            image=page_image,
            rect=rect_dict,  # type: ignore
        )
    except OCRServiceError as e:
        structured_logger.log_error(
            "OCR extraction failed",
            pdf_id=body.pdf_id,
            page=body.page,
        )
        raise HTTPException(
            status_code=503,
            detail="OCR processing failed. Please try again.",
        )

    # Generate unique result ID (FR-015)
    result_id = str(uuid.uuid4())

    structured_logger.log_event(
        "OCR extraction completed",
        pdf_id=body.pdf_id,
        page=body.page,
        result_id=result_id,
        text_length=len(extracted_text),
    )

    return SnipResponse(
        id=result_id,
        text=extracted_text,
    )
