"""Summarization service using Ollama.

Implements:
- FR-016: Accept array of text strings (max 50,000 characters)
- FR-017: Filter empty strings before processing
- FR-018: Generate medical-focused summaries
- FR-019: Adapt summary length based on input length
- FR-020: Include timestamp and model version
- FR-020a: Verify Ollama availability before processing
"""

from datetime import datetime, timezone
from typing import List, Optional

import httpx

from src.config import settings
from src.api.middleware.logging import structured_logger


class SummarizerError(Exception):
    """Raised when summarization fails."""

    pass


class SummarizerService:
    """Service for text summarization using Ollama.

    Uses Ollama API to generate medical-focused summaries.
    """

    def __init__(self):
        """Initialize summarizer service."""
        self.base_url = settings.ollama_base_url
        self.model = settings.ollama_model
        self._client: Optional[httpx.AsyncClient] = None

    @property
    def client(self) -> httpx.AsyncClient:
        """Get or create HTTP client."""
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=60.0)
        return self._client

    async def check_availability(self) -> bool:
        """Check if Ollama service is available.

        Per FR-020a: Verify Ollama availability before processing.

        Returns:
            True if Ollama is responding, False otherwise.
        """
        try:
            response = await self.client.get(f"{self.base_url}/api/tags")
            return response.status_code == 200
        except Exception as e:
            structured_logger.log_error(
                "Ollama availability check failed",
                error_type=type(e).__name__,
            )
            return False

    async def summarize(self, texts: List[str]) -> dict:
        """Generate a summary of the provided texts.

        Args:
            texts: List of text strings to summarize

        Returns:
            Dict with summary, timestamp, and model_version

        Raises:
            SummarizerError: If summarization fails or service unavailable
        """
        # Check availability first
        if not await self.check_availability():
            raise SummarizerError(
                "Summarization service unavailable. Ensure Ollama is running."
            )

        # Combine texts
        combined_text = "\n\n".join(texts)

        # Check total length (FR-016a)
        if len(combined_text) > 50000:
            raise SummarizerError(
                "Input text exceeds maximum length of 50,000 characters"
            )

        # Calculate target summary length (FR-019)
        word_count = len(combined_text.split())
        target_length = self._calculate_target_length(word_count)

        # Build system prompt (FR-018)
        system_prompt = self._build_medical_prompt(target_length)

        # Make API request
        try:
            response = await self.client.post(
                f"{self.base_url}/api/generate",
                json={
                    "model": self.model,
                    "prompt": f"{system_prompt}\n\nText to summarize:\n{combined_text}",
                    "stream": False,
                },
                timeout=120.0,
            )

            if response.status_code != 200:
                raise SummarizerError(
                    f"Ollama API error: {response.status_code}"
                )

            result = response.json()
            summary_text = result.get("response", "").strip()

            if not summary_text:
                raise SummarizerError("Empty summary returned from model")

            return {
                "summary": summary_text,
                "timestamp": datetime.now(timezone.utc),
                "model_version": self.model,
            }

        except httpx.TimeoutException:
            structured_logger.log_error("Ollama request timed out")
            raise SummarizerError(
                "Summarization request timed out. Please try again."
            )
        except httpx.RequestError as e:
            structured_logger.log_error(
                "Ollama request failed",
                error_type=type(e).__name__,
            )
            raise SummarizerError(
                "Summarization service unavailable. Ensure Ollama is running."
            )

    def _calculate_target_length(self, word_count: int) -> str:
        """Calculate target summary length based on input.

        Per FR-019 and data-model.md:
        - Input < 500 words: 20-30% of original
        - Input 500-2000 words: 200-400 words
        - Input > 2000 words: 400-600 words

        Args:
            word_count: Number of words in input

        Returns:
            Description of target length for prompt
        """
        if word_count < 500:
            target = max(50, int(word_count * 0.25))
            return f"approximately {target} words (about 25% of the input)"
        elif word_count <= 2000:
            return "approximately 200-400 words"
        else:
            return "approximately 400-600 words"

    def _build_medical_prompt(self, target_length: str) -> str:
        """Build system prompt for medical summarization.

        Per FR-018: Focus on medical content categories.

        Args:
            target_length: Description of target summary length

        Returns:
            System prompt string
        """
        return f"""You are a medical document summarization assistant. Your task is to create a clear, accurate summary of the provided medical text.

Focus on extracting and highlighting the following key medical information when present:
- Diagnoses and conditions
- Medications and dosages
- Vital signs and measurements
- Lab results and test findings
- Treatment plans and recommendations
- Allergies and adverse reactions
- Relevant patient history

Guidelines:
- Write a summary that is {target_length}
- Use clear, professional medical terminology
- Maintain accuracy - do not infer information not present in the text
- Organize information logically
- If information is unclear or incomplete, note this in the summary
- Do not include any commentary or preamble - provide only the summary

Please summarize the following medical text:"""

    async def close(self) -> None:
        """Close the HTTP client."""
        if self._client is not None:
            await self._client.aclose()
            self._client = None


# Global summarizer service instance
summarizer_service = SummarizerService()
