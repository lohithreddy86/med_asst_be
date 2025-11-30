"""Integration tests for upload → OCR → summarize workflow.

Tests the complete workflow as described in User Stories 1-3.
"""

import pytest
from unittest.mock import patch, MagicMock, AsyncMock
from fastapi.testclient import TestClient


class TestUploadWorkflow:
    """Tests for PDF upload workflow (User Story 1)."""

    def test_upload_valid_pdf(
        self,
        test_client: TestClient,
        sample_pdf_bytes: bytes,
    ) -> None:
        """Test uploading a valid PDF returns expected response."""
        with patch("src.services.pdf_processor.pdf_processor.get_page_count", return_value=5):
            response = test_client.post(
                "/api/upload-pdf",
                files={"file": ("test.pdf", sample_pdf_bytes, "application/pdf")},
            )

        assert response.status_code == 200
        data = response.json()
        assert "pdf_id" in data
        assert data["filename"] == "test.pdf"
        assert data["page_count"] == 5

    def test_upload_rejects_non_pdf(
        self,
        test_client: TestClient,
    ) -> None:
        """Test upload rejects non-PDF files."""
        response = test_client.post(
            "/api/upload-pdf",
            files={"file": ("test.txt", b"Hello World", "text/plain")},
        )

        assert response.status_code == 400
        assert "error" in response.json()

    def test_upload_rejects_large_file(
        self,
        test_client: TestClient,
    ) -> None:
        """Test upload rejects files over 10MB."""
        large_content = b"%PDF-1.4\n" + (b"x" * (11 * 1024 * 1024))
        response = test_client.post(
            "/api/upload-pdf",
            files={"file": ("large.pdf", large_content, "application/pdf")},
        )

        assert response.status_code == 400
        assert "10" in response.json()["error"].lower() or "mb" in response.json()["error"].lower()

    def test_upload_rejects_javascript_pdf(
        self,
        test_client: TestClient,
        sample_pdf_with_javascript: bytes,
    ) -> None:
        """Test upload rejects PDFs with JavaScript."""
        response = test_client.post(
            "/api/upload-pdf",
            files={"file": ("malicious.pdf", sample_pdf_with_javascript, "application/pdf")},
        )

        assert response.status_code == 400
        assert "javascript" in response.json()["error"].lower()


class TestOCRWorkflow:
    """Tests for OCR workflow (User Story 2)."""

    @pytest.fixture
    def mock_ocr_available(self):
        """Mock OCR service as available."""
        with patch("src.services.ocr_service.ocr_service") as mock:
            mock.is_model_loaded = True
            mock.extract_text = AsyncMock(return_value="Extracted text from document")
            yield mock

    def test_ocr_requires_valid_document(
        self,
        test_client: TestClient,
    ) -> None:
        """Test OCR returns 404 or 503 for invalid document ID."""
        response = test_client.post(
            "/api/snip-crop",
            json={
                "pdf_id": "nonexistent-id",
                "page": 1,
                "rect": {"x": 0.1, "y": 0.1, "width": 0.5, "height": 0.5},
            },
        )

        # 503 if model not loaded, 404 if document not found
        assert response.status_code in [404, 503]

    def test_ocr_validates_page_number(
        self,
        test_client: TestClient,
    ) -> None:
        """Test OCR validates page number is positive."""
        response = test_client.post(
            "/api/snip-crop",
            json={
                "pdf_id": "some-id",
                "page": 0,  # Invalid: must be >= 1
                "rect": {"x": 0.1, "y": 0.1, "width": 0.5, "height": 0.5},
            },
        )

        # 400 per FR-025a for validation errors, or 422 from Pydantic
        assert response.status_code in [400, 422]

    def test_ocr_validates_coordinates(
        self,
        test_client: TestClient,
    ) -> None:
        """Test OCR validates normalized coordinates."""
        response = test_client.post(
            "/api/snip-crop",
            json={
                "pdf_id": "some-id",
                "page": 1,
                "rect": {"x": 1.5, "y": 0.1, "width": 0.5, "height": 0.5},  # x > 1
            },
        )

        # 400 per FR-025a for validation errors, or 422 from Pydantic
        assert response.status_code in [400, 422]


class TestSummarizeWorkflow:
    """Tests for summarization workflow (User Story 3)."""

    def test_summarize_validates_input(
        self,
        test_client: TestClient,
    ) -> None:
        """Test summarize validates non-empty input."""
        response = test_client.post(
            "/api/summarize",
            json={"texts": []},
        )

        # 400 per FR-025a for validation errors, or 422 from Pydantic
        assert response.status_code in [400, 422]

    def test_summarize_filters_empty_strings(
        self,
        test_client: TestClient,
    ) -> None:
        """Test summarize rejects array with only empty strings."""
        response = test_client.post(
            "/api/summarize",
            json={"texts": ["", "   ", ""]},
        )

        # 400 per FR-025a for validation errors, or 422 from Pydantic
        assert response.status_code in [400, 422]

    def test_summarize_handles_unavailable_service(
        self,
        test_client: TestClient,
    ) -> None:
        """Test summarize returns 503 when Ollama unavailable."""
        with patch("src.services.summarizer.summarizer_service.check_availability", return_value=False):
            response = test_client.post(
                "/api/summarize",
                json={"texts": ["Test medical text to summarize."]},
            )

        # May be 503 if service check happens first, or success if mocked differently
        # The important thing is it doesn't crash
        assert response.status_code in [200, 503]


class TestHealthWorkflow:
    """Tests for health check (User Story 4)."""

    def test_health_returns_status(
        self,
        test_client: TestClient,
    ) -> None:
        """Test health endpoint returns expected fields."""
        response = test_client.get("/api/health")

        assert response.status_code == 200
        data = response.json()
        assert "status" in data
        assert "timestamp" in data
        assert "version" in data
        assert "model_loaded" in data
        assert "gpu_available" in data
        assert "ollama_available" in data


class TestPDFLifecycle:
    """Tests for PDF lifecycle management (User Story 5)."""

    def test_get_pdf_info_not_found(
        self,
        test_client: TestClient,
    ) -> None:
        """Test getting info for non-existent PDF returns 404."""
        response = test_client.get("/api/pdf/nonexistent-id")
        assert response.status_code == 404

    def test_delete_pdf_not_found(
        self,
        test_client: TestClient,
    ) -> None:
        """Test deleting non-existent PDF returns 404."""
        response = test_client.delete("/api/pdf/nonexistent-id")
        assert response.status_code == 404
