"""Summary request and response models.

Models for AI-powered text summarization per data-model.md.
"""

from datetime import datetime
from typing import List

from pydantic import BaseModel, Field, field_validator


class SummarizeRequest(BaseModel):
    """Request model for text summarization.

    Per FR-016, FR-017: Accepts array of text strings, filters empty strings.
    """

    texts: List[str] = Field(
        ...,
        min_length=1,
        description="Array of text strings to summarize",
    )

    @field_validator("texts")
    @classmethod
    def validate_texts(cls, v: List[str]) -> List[str]:
        """Validate texts array is non-empty after filtering."""
        # Filter empty strings (FR-017)
        filtered = [text.strip() for text in v if text.strip()]
        if not filtered:
            raise ValueError("texts array must contain at least one non-empty string")
        return filtered


class SummarizeResponse(BaseModel):
    """Response model for text summarization.

    Per FR-020: Includes timestamp and model version.
    """

    summary: str = Field(
        ...,
        description="Generated summary text",
    )
    timestamp: datetime = Field(
        ...,
        description="When the summary was generated (UTC)",
    )
    model_version: str = Field(
        ...,
        description="Identifier of the AI model used",
    )

    class Config:
        json_encoders = {datetime: lambda v: v.isoformat()}
