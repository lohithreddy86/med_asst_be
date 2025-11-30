"""OCR request and response models.

Models for text extraction (OCR) operations per data-model.md.
"""

from typing import Optional

from pydantic import BaseModel, Field, field_validator


class NormalizedRect(BaseModel):
    """Normalized rectangle coordinates for region selection.

    Uses PDF coordinate system:
    - Origin at bottom-left of page
    - Y-axis increases upward
    - All values normalized to 0-1 range
    """

    x: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Left edge as fraction of page width (0-1)",
    )
    y: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Bottom edge as fraction of page height (0-1, PDF coords)",
    )
    width: float = Field(
        ...,
        gt=0.0,
        le=1.0,
        description="Width as fraction of page width (0-1)",
    )
    height: float = Field(
        ...,
        gt=0.0,
        le=1.0,
        description="Height as fraction of page height (0-1)",
    )

    @field_validator("x")
    @classmethod
    def validate_x_bounds(cls, v: float, info) -> float:
        """Validate x coordinate."""
        return v

    @field_validator("width")
    @classmethod
    def validate_width_bounds(cls, v: float, info) -> float:
        """Validate width - full bounds check done in model_validator."""
        return v

    def model_post_init(self, __context) -> None:
        """Validate that rect stays within page bounds."""
        if self.x + self.width > 1.0:
            raise ValueError("Invalid rect: x + width exceeds 1")
        if self.y + self.height > 1.0:
            raise ValueError("Invalid rect: y + height exceeds 1")


class SnipRequest(BaseModel):
    """Request model for OCR text extraction.

    Per FR-008: Accepts document identifier, page number, and region coordinates.
    """

    pdf_id: str = Field(
        ...,
        min_length=1,
        description="Reference to uploaded PDF document",
    )
    page: int = Field(
        ...,
        ge=1,
        description="Target page number (1-indexed)",
    )
    rect: NormalizedRect = Field(
        ...,
        description="Region to extract text from (normalized coordinates)",
    )


class SnipResponse(BaseModel):
    """Response model for OCR text extraction.

    Per FR-014, FR-015: Returns extracted text and unique identifier.
    """

    id: str = Field(
        ...,
        description="Unique identifier for this OCR result",
    )
    text: str = Field(
        ...,
        description="Extracted text content (may be empty)",
    )
    image_id: Optional[str] = Field(
        default=None,
        description="Reference to cropped image (for debugging)",
    )
