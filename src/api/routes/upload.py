"""Upload endpoint for PDF documents.

Implements:
- FR-001: Accept PDF file uploads via multipart/form-data
- FR-002 through FR-007a: All upload validation requirements
"""

from fastapi import APIRouter, File, UploadFile, HTTPException, Request

from src.api.middleware.rate_limit import limiter, get_rate_limit_upload
from src.services.storage import storage_service, StorageError
from src.services.pdf_processor import pdf_processor, PDFProcessingError
from src.models.pdf_document import UploadResponse
from src.api.middleware.logging import structured_logger


router = APIRouter(prefix="/api", tags=["upload"])


@router.post(
    "/upload-pdf",
    response_model=UploadResponse,
    responses={
        400: {"description": "Invalid PDF or validation error"},
        429: {"description": "Rate limit exceeded"},
        503: {"description": "Storage service unavailable"},
    },
)
@limiter.limit(get_rate_limit_upload)
async def upload_pdf(request: Request, file: UploadFile = File(...)) -> UploadResponse:
    """Upload a PDF document.

    Accepts a PDF file via multipart/form-data and returns a unique identifier
    for subsequent operations.

    Args:
        request: FastAPI request (for rate limiting)
        file: Uploaded PDF file

    Returns:
        UploadResponse with pdf_id, filename, size, page_count

    Raises:
        HTTPException 400: If file is invalid (type, size, security)
        HTTPException 503: If storage service is unavailable
    """
    # Read file content
    try:
        file_bytes = await file.read()
    except Exception as e:
        structured_logger.log_error(
            "Failed to read uploaded file",
            error_type=type(e).__name__,
        )
        raise HTTPException(status_code=400, detail="Failed to read uploaded file")

    # Validate the upload
    validation = pdf_processor.validate_upload(
        file_bytes=file_bytes,
        content_type=file.content_type,
        max_size_mb=10,
    )

    if not validation["is_valid"]:
        raise HTTPException(status_code=400, detail=validation["error"])

    # Check for password protection using pypdfium2
    try:
        if pdf_processor.is_password_protected(file_bytes):
            raise HTTPException(
                status_code=400,
                detail="Password-protected PDFs are not supported",
            )
    except PDFProcessingError as e:
        raise HTTPException(status_code=400, detail=str(e))

    # Extract page count
    try:
        page_count = pdf_processor.get_page_count(file_bytes)
    except PDFProcessingError as e:
        raise HTTPException(status_code=400, detail=str(e))

    # Store the document
    try:
        document = await storage_service.add_document(
            pdf_bytes=file_bytes,
            filename=file.filename or "document.pdf",
            page_count=page_count,
        )
    except StorageError:
        raise HTTPException(
            status_code=503,
            detail="Storage service temporarily unavailable",
        )

    return UploadResponse(
        pdf_id=document.pdf_id,
        filename=document.filename,
        size=document.size,
        page_count=document.page_count,
    )
