"""PDF Document model.

Represents an uploaded PDF file stored in the system.
Used for upload responses and storage index entries.
"""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class PDFDocument(BaseModel):
    """Internal representation of an uploaded PDF document.

    Used for storage index entries with all fields including file_path.
    """

    pdf_id: str = Field(..., description="Unique identifier (UUID v4)")
    filename: str = Field(..., max_length=255, description="Original filename (sanitized)")
    size: int = Field(..., gt=0, le=10485760, description="File size in bytes")
    page_count: int = Field(..., ge=1, description="Number of pages in the PDF")
    uploaded_at: datetime = Field(..., description="When the document was uploaded (UTC)")
    expires_at: datetime = Field(..., description="When the document will be deleted (UTC)")
    file_path: str = Field(..., description="Filesystem path to stored PDF")

    class Config:
        json_encoders = {datetime: lambda v: v.isoformat()}


class UploadResponse(BaseModel):
    """Response model for successful PDF upload.

    Per API contract: returns pdf_id, filename, size, page_count.
    Does NOT expose internal file_path or timestamps.
    """

    pdf_id: str = Field(..., description="Unique identifier for subsequent operations")
    filename: str = Field(..., description="Original filename")
    size: int = Field(..., description="File size in bytes")
    page_count: int = Field(..., description="Number of pages in the PDF")


class PdfInfoResponse(BaseModel):
    """Response model for PDF info endpoint.

    Per FR-022: Returns document metadata by identifier.
    """

    pdf_id: str = Field(..., description="Document identifier")
    filename: str = Field(..., description="Original filename")
    size: int = Field(..., description="File size in bytes")
    page_count: int = Field(..., description="Number of pages")
    uploaded_at: datetime = Field(..., description="Upload timestamp (UTC)")
    expires_at: datetime = Field(..., description="Expiration timestamp (UTC)")

    class Config:
        json_encoders = {datetime: lambda v: v.isoformat()}

    @classmethod
    def from_document(cls, doc: PDFDocument) -> "PdfInfoResponse":
        """Create response from internal document model."""
        return cls(
            pdf_id=doc.pdf_id,
            filename=doc.filename,
            size=doc.size,
            page_count=doc.page_count,
            uploaded_at=doc.uploaded_at,
            expires_at=doc.expires_at,
        )
