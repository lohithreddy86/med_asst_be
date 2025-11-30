"""PDF processing service.

Implements:
- FR-002: Validate uploaded files are PDF format (MIME type)
- FR-003: Reject files exceeding 10MB
- FR-005: Extract page count from uploaded PDFs
- FR-006: Scan PDF for malicious content
- FR-007a: Reject password-protected PDFs
- FR-012: Convert PDF pages to images at 300 DPI
"""

from pathlib import Path
from typing import Optional, Tuple
from io import BytesIO

import pypdfium2 as pdfium
from PIL import Image

from src.config import settings
from src.utils.validators import (
    validate_pdf_mime_type,
    validate_pdf_magic_bytes,
    validate_file_size,
    validate_pdf_security,
    ValidationResult,
)
from src.api.middleware.logging import structured_logger


class PDFProcessingError(Exception):
    """Raised when PDF processing fails."""

    pass


class PDFProcessor:
    """Service for PDF validation and processing."""

    def __init__(self):
        """Initialize PDF processor."""
        self.dpi = settings.ocr_dpi

    def validate_upload(
        self,
        file_bytes: bytes,
        content_type: Optional[str],
        max_size_mb: int = 10,
    ) -> ValidationResult:
        """Validate an uploaded PDF file.

        Performs all validation checks in order:
        1. File size
        2. MIME type
        3. Magic bytes (PDF signature)
        4. Security scan (JavaScript, URIs, launch actions)
        5. Password protection

        Args:
            file_bytes: Raw file content
            content_type: MIME type from upload request
            max_size_mb: Maximum allowed file size in MB

        Returns:
            ValidationResult with is_valid and error message
        """
        # Check file size first (FR-003)
        result = validate_file_size(len(file_bytes), max_size_mb)
        if not result["is_valid"]:
            return result

        # Check MIME type (FR-002)
        result = validate_pdf_mime_type(content_type)
        if not result["is_valid"]:
            return result

        # Check magic bytes
        result = validate_pdf_magic_bytes(file_bytes)
        if not result["is_valid"]:
            return result

        # Comprehensive security validation (FR-006, FR-007a)
        result = validate_pdf_security(file_bytes)
        if not result["is_valid"]:
            return result

        return {"is_valid": True, "error": None}

    def get_page_count(self, file_bytes: bytes) -> int:
        """Extract page count from PDF.

        Args:
            file_bytes: PDF file content

        Returns:
            Number of pages in the PDF

        Raises:
            PDFProcessingError: If PDF cannot be parsed
        """
        try:
            pdf = pdfium.PdfDocument(file_bytes)
            count = len(pdf)
            pdf.close()
            return count
        except Exception as e:
            structured_logger.log_error(
                "Failed to get page count",
                error_type=type(e).__name__,
            )
            raise PDFProcessingError("Failed to process PDF file") from e

    def is_password_protected(self, file_bytes: bytes) -> bool:
        """Check if PDF requires a password to open.

        Uses pypdfium2 to attempt opening the PDF.

        Args:
            file_bytes: PDF file content

        Returns:
            True if password protected, False otherwise
        """
        try:
            pdf = pdfium.PdfDocument(file_bytes)
            pdf.close()
            return False
        except pdfium.PdfiumError as e:
            # Check if error is related to password protection
            error_msg = str(e).lower()
            if "password" in error_msg or "encrypt" in error_msg:
                return True
            # Re-raise other errors
            raise PDFProcessingError("Failed to process PDF file") from e
        except Exception as e:
            raise PDFProcessingError("Failed to process PDF file") from e

    def render_page(
        self,
        pdf_path: Path,
        page_number: int,
        dpi: Optional[int] = None,
    ) -> Image.Image:
        """Render a PDF page to an image.

        Per FR-012: Renders at 300 DPI for accurate OCR.

        Args:
            pdf_path: Path to PDF file
            page_number: Page number (1-indexed)
            dpi: DPI for rendering (default: from settings)

        Returns:
            PIL Image of the rendered page

        Raises:
            PDFProcessingError: If rendering fails
            ValueError: If page number is invalid
        """
        if dpi is None:
            dpi = self.dpi

        try:
            pdf = pdfium.PdfDocument(str(pdf_path))

            # Convert to 0-indexed
            page_index = page_number - 1

            if page_index < 0 or page_index >= len(pdf):
                pdf.close()
                raise ValueError(f"Invalid page number: {page_number}. Document has {len(pdf)} pages.")

            page = pdf[page_index]

            # Render at specified DPI
            # Scale factor: DPI / 72 (PDF standard is 72 DPI)
            scale = dpi / 72.0
            bitmap = page.render(scale=scale)

            # Convert to PIL Image
            pil_image = bitmap.to_pil()

            pdf.close()
            return pil_image

        except ValueError:
            raise
        except Exception as e:
            structured_logger.log_error(
                "Failed to render PDF page",
                page_number=page_number,
                error_type=type(e).__name__,
            )
            raise PDFProcessingError(f"Failed to render page {page_number}") from e

    def render_page_from_bytes(
        self,
        pdf_bytes: bytes,
        page_number: int,
        dpi: Optional[int] = None,
    ) -> Image.Image:
        """Render a PDF page from bytes to an image.

        Args:
            pdf_bytes: PDF file content
            page_number: Page number (1-indexed)
            dpi: DPI for rendering (default: from settings)

        Returns:
            PIL Image of the rendered page

        Raises:
            PDFProcessingError: If rendering fails
            ValueError: If page number is invalid
        """
        if dpi is None:
            dpi = self.dpi

        try:
            pdf = pdfium.PdfDocument(pdf_bytes)

            # Convert to 0-indexed
            page_index = page_number - 1

            if page_index < 0 or page_index >= len(pdf):
                pdf.close()
                raise ValueError(f"Invalid page number: {page_number}. Document has {len(pdf)} pages.")

            page = pdf[page_index]

            # Render at specified DPI
            scale = dpi / 72.0
            bitmap = page.render(scale=scale)

            # Convert to PIL Image
            pil_image = bitmap.to_pil()

            pdf.close()
            return pil_image

        except ValueError:
            raise
        except Exception as e:
            structured_logger.log_error(
                "Failed to render PDF page from bytes",
                page_number=page_number,
                error_type=type(e).__name__,
            )
            raise PDFProcessingError(f"Failed to render page {page_number}") from e

    def get_page_dimensions(self, pdf_path: Path, page_number: int) -> Tuple[float, float]:
        """Get the dimensions of a PDF page in points.

        Args:
            pdf_path: Path to PDF file
            page_number: Page number (1-indexed)

        Returns:
            Tuple of (width, height) in points

        Raises:
            PDFProcessingError: If reading fails
            ValueError: If page number is invalid
        """
        try:
            pdf = pdfium.PdfDocument(str(pdf_path))
            page_index = page_number - 1

            if page_index < 0 or page_index >= len(pdf):
                pdf.close()
                raise ValueError(f"Invalid page number: {page_number}")

            page = pdf[page_index]
            width = page.get_width()
            height = page.get_height()
            pdf.close()

            return (width, height)

        except ValueError:
            raise
        except Exception as e:
            structured_logger.log_error(
                "Failed to get page dimensions",
                page_number=page_number,
                error_type=type(e).__name__,
            )
            raise PDFProcessingError(f"Failed to get dimensions for page {page_number}") from e


# Global processor instance
pdf_processor = PDFProcessor()
