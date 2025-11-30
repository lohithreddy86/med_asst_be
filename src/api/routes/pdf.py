"""PDF document lifecycle endpoints.

Implements:
- FR-022: Provide endpoint to retrieve document metadata by identifier
- FR-023: Provide endpoint to delete documents by identifier
"""

from fastapi import APIRouter, HTTPException

from src.services.storage import storage_service, StorageError
from src.models.pdf_document import PdfInfoResponse
from src.api.middleware.logging import structured_logger


router = APIRouter(prefix="/api", tags=["pdf"])


@router.get(
    "/pdf/{pdf_id}",
    response_model=PdfInfoResponse,
    responses={
        404: {"description": "Document not found"},
        503: {"description": "Storage service unavailable"},
    },
)
async def get_pdf_info(pdf_id: str) -> PdfInfoResponse:
    """Get metadata for a PDF document.

    Per FR-022: Returns document metadata by identifier.

    Args:
        pdf_id: Document identifier

    Returns:
        PdfInfoResponse with document metadata

    Raises:
        HTTPException 404: If document not found
        HTTPException 503: If storage service unavailable
    """
    try:
        document = await storage_service.get_document(pdf_id)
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

    return PdfInfoResponse.from_document(document)


@router.delete(
    "/pdf/{pdf_id}",
    responses={
        200: {"description": "Document deleted"},
        404: {"description": "Document not found"},
        503: {"description": "Storage service unavailable"},
    },
)
async def delete_pdf(pdf_id: str) -> dict:
    """Delete a PDF document.

    Per FR-023: Delete document by identifier.

    Args:
        pdf_id: Document identifier

    Returns:
        Success message

    Raises:
        HTTPException 404: If document not found
        HTTPException 503: If storage service unavailable
    """
    try:
        deleted = await storage_service.delete_document(pdf_id)
    except StorageError:
        raise HTTPException(
            status_code=503,
            detail="Storage service temporarily unavailable",
        )

    if not deleted:
        raise HTTPException(
            status_code=404,
            detail="PDF not found",
        )

    structured_logger.log_event("Document deleted via API", pdf_id=pdf_id)

    return {"message": "Document deleted successfully"}
