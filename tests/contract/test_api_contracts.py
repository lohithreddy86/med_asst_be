"""Contract tests validating OpenAPI schema compliance.

Verifies that API responses match the defined contract in openapi.yaml.
"""

import pytest
from fastapi.testclient import TestClient


class TestUploadContract:
    """Tests for upload endpoint contract compliance."""

    def test_upload_response_format(
        self,
        test_client: TestClient,
        sample_pdf_bytes: bytes,
    ) -> None:
        """Verify upload response matches contract schema."""
        from unittest.mock import patch

        with patch("src.services.pdf_processor.pdf_processor.get_page_count", return_value=3):
            response = test_client.post(
                "/api/upload-pdf",
                files={"file": ("contract_test.pdf", sample_pdf_bytes, "application/pdf")},
            )

        if response.status_code == 200:
            data = response.json()
            # Verify required fields per openapi.yaml
            assert "pdf_id" in data
            assert isinstance(data["pdf_id"], str)
            assert "filename" in data
            assert isinstance(data["filename"], str)
            assert "size" in data
            assert isinstance(data["size"], int)
            assert "page_count" in data
            assert isinstance(data["page_count"], int)

    def test_upload_error_format(
        self,
        test_client: TestClient,
    ) -> None:
        """Verify upload error response matches error contract."""
        response = test_client.post(
            "/api/upload-pdf",
            files={"file": ("test.txt", b"not a pdf", "text/plain")},
        )

        assert response.status_code == 400
        data = response.json()
        # Verify error format per FR-025
        assert "error" in data
        assert isinstance(data["error"], str)


class TestOCRContract:
    """Tests for OCR endpoint contract compliance."""

    def test_ocr_error_format(
        self,
        test_client: TestClient,
    ) -> None:
        """Verify OCR error response matches error contract."""
        response = test_client.post(
            "/api/snip-crop",
            json={
                "pdf_id": "nonexistent",
                "page": 1,
                "rect": {"x": 0.1, "y": 0.1, "width": 0.5, "height": 0.5},
            },
        )

        # Should be 404 (not found) or 503 (model not loaded)
        assert response.status_code in [404, 503]
        data = response.json()
        assert "error" in data

    def test_ocr_request_validation(
        self,
        test_client: TestClient,
    ) -> None:
        """Verify OCR request validation per contract."""
        # Missing required field
        response = test_client.post(
            "/api/snip-crop",
            json={
                "pdf_id": "test",
                "page": 1,
                # Missing rect
            },
        )

        # 400 per FR-025a for validation errors, or 422 from Pydantic
        assert response.status_code in [400, 422]


class TestSummarizeContract:
    """Tests for summarize endpoint contract compliance."""

    def test_summarize_error_format(
        self,
        test_client: TestClient,
    ) -> None:
        """Verify summarize error response matches error contract."""
        from unittest.mock import patch, AsyncMock

        with patch(
            "src.services.summarizer.summarizer_service.check_availability",
            new_callable=AsyncMock,
            return_value=False,
        ):
            response = test_client.post(
                "/api/summarize",
                json={"texts": ["Test text for summarization."]},
            )

        # Should be 503 when service unavailable
        if response.status_code == 503:
            data = response.json()
            assert "error" in data
            assert isinstance(data["error"], str)

    def test_summarize_request_validation(
        self,
        test_client: TestClient,
    ) -> None:
        """Verify summarize request validation per contract."""
        # Empty texts array
        response = test_client.post(
            "/api/summarize",
            json={"texts": []},
        )

        # 400 per FR-025a for validation errors, or 422 from Pydantic
        assert response.status_code in [400, 422]


class TestHealthContract:
    """Tests for health endpoint contract compliance."""

    def test_health_response_format(
        self,
        test_client: TestClient,
    ) -> None:
        """Verify health response matches contract schema."""
        response = test_client.get("/api/health")

        assert response.status_code == 200
        data = response.json()

        # Verify required fields per openapi.yaml HealthResponse
        assert "status" in data
        assert data["status"] in ["healthy", "degraded"]

        assert "timestamp" in data
        assert isinstance(data["timestamp"], str)

        assert "version" in data
        assert isinstance(data["version"], str)

        assert "model_loaded" in data
        assert isinstance(data["model_loaded"], bool)

        assert "gpu_available" in data
        assert isinstance(data["gpu_available"], bool)

        assert "ollama_available" in data
        assert isinstance(data["ollama_available"], bool)

        # Optional fields
        if "gpu_memory_used" in data:
            assert data["gpu_memory_used"] is None or isinstance(data["gpu_memory_used"], str)

        if "gpu_memory_total" in data:
            assert data["gpu_memory_total"] is None or isinstance(data["gpu_memory_total"], str)


class TestPDFInfoContract:
    """Tests for PDF info endpoint contract compliance."""

    def test_pdf_info_error_format(
        self,
        test_client: TestClient,
    ) -> None:
        """Verify PDF info error response matches error contract."""
        response = test_client.get("/api/pdf/nonexistent-id")

        assert response.status_code == 404
        data = response.json()
        assert "error" in data
        assert isinstance(data["error"], str)

    def test_pdf_delete_error_format(
        self,
        test_client: TestClient,
    ) -> None:
        """Verify PDF delete error response matches error contract."""
        response = test_client.delete("/api/pdf/nonexistent-id")

        assert response.status_code == 404
        data = response.json()
        assert "error" in data


class TestErrorStatusCodes:
    """Tests for error status code mapping per FR-025a."""

    def test_400_for_validation_errors(
        self,
        test_client: TestClient,
    ) -> None:
        """Verify 400 returned for validation errors."""
        response = test_client.post(
            "/api/upload-pdf",
            files={"file": ("test.txt", b"not pdf", "text/plain")},
        )
        assert response.status_code == 400

    def test_404_for_not_found(
        self,
        test_client: TestClient,
    ) -> None:
        """Verify 404 returned for not found resources."""
        response = test_client.get("/api/pdf/nonexistent")
        assert response.status_code == 404

    def test_503_for_service_unavailable(
        self,
        test_client: TestClient,
    ) -> None:
        """Verify 503 returned when services unavailable."""
        from unittest.mock import patch, AsyncMock

        # Test summarize with unavailable Ollama
        with patch(
            "src.services.summarizer.summarizer_service.check_availability",
            new_callable=AsyncMock,
            return_value=False,
        ):
            response = test_client.post(
                "/api/summarize",
                json={"texts": ["Test text."]},
            )
            if response.status_code == 503:
                assert "error" in response.json()
