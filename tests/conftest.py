"""Pytest configuration and fixtures.

Provides common fixtures for testing the Medical Document OCR API.
"""

import os
import tempfile
import shutil
from typing import Generator
from unittest.mock import MagicMock, AsyncMock

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def test_client() -> Generator[TestClient, None, None]:
    """Create a test client for the FastAPI application.

    Uses TestClient for synchronous testing of async endpoints.
    """
    # Import here to avoid circular imports and ensure fresh app instance
    from src.main import create_app

    app = create_app()
    with TestClient(app) as client:
        yield client


@pytest.fixture
def temp_storage_dir() -> Generator[str, None, None]:
    """Create a temporary directory for PDF storage during tests.

    Automatically cleans up after test completion.
    """
    temp_dir = tempfile.mkdtemp(prefix="med_asst_test_")
    yield temp_dir
    # Cleanup
    shutil.rmtree(temp_dir, ignore_errors=True)


@pytest.fixture
def mock_storage_service() -> MagicMock:
    """Create a mock storage service for testing without filesystem access.

    Returns:
        MagicMock configured with common storage service methods.
    """
    mock = MagicMock()
    mock.add_document = AsyncMock(return_value="test-uuid-1234")
    mock.get_document = AsyncMock(return_value=None)
    mock.delete_document = AsyncMock(return_value=True)
    mock.cleanup_expired = AsyncMock(return_value=0)
    return mock


@pytest.fixture
def mock_ocr_service() -> MagicMock:
    """Create a mock OCR service for testing without model loading.

    Returns:
        MagicMock configured with common OCR service methods.
    """
    mock = MagicMock()
    mock.is_model_loaded = True
    mock.extract_text = AsyncMock(return_value="Extracted text from OCR")
    mock.get_model_info = MagicMock(
        return_value={"model_id": "test-model", "loaded": True}
    )
    return mock


@pytest.fixture
def mock_summarizer_service() -> MagicMock:
    """Create a mock summarizer service for testing without Ollama connection.

    Returns:
        MagicMock configured with common summarizer service methods.
    """
    mock = MagicMock()
    mock.is_available = AsyncMock(return_value=True)
    mock.summarize = AsyncMock(
        return_value={
            "summary": "Test summary of medical content.",
            "timestamp": "2025-01-01T00:00:00Z",
            "model_version": "test-model",
        }
    )
    return mock


@pytest.fixture
def sample_pdf_bytes() -> bytes:
    """Generate minimal valid PDF bytes for testing.

    Creates a simple PDF structure that passes magic byte validation
    but is not a fully functional PDF.
    """
    return b"""%PDF-1.4
1 0 obj
<< /Type /Catalog /Pages 2 0 R >>
endobj
2 0 obj
<< /Type /Pages /Kids [3 0 R] /Count 1 >>
endobj
3 0 obj
<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] >>
endobj
xref
0 4
0000000000 65535 f
0000000009 00000 n
0000000058 00000 n
0000000115 00000 n
trailer
<< /Size 4 /Root 1 0 R >>
startxref
196
%%EOF"""


@pytest.fixture
def sample_pdf_with_javascript() -> bytes:
    """Generate PDF bytes containing JavaScript (should be rejected).

    Creates a PDF structure with embedded JavaScript action.
    """
    return b"""%PDF-1.4
1 0 obj
<< /Type /Catalog /Pages 2 0 R /OpenAction << /S /JavaScript /JS (alert('test')) >> >>
endobj
2 0 obj
<< /Type /Pages /Kids [] /Count 0 >>
endobj
xref
0 3
trailer
<< /Size 3 /Root 1 0 R >>
startxref
200
%%EOF"""


@pytest.fixture
def sample_pdf_with_uri() -> bytes:
    """Generate PDF bytes containing external URI (should be rejected).

    Creates a PDF structure with external URI reference.
    """
    return b"""%PDF-1.4
1 0 obj
<< /Type /Catalog /Pages 2 0 R >>
endobj
2 0 obj
<< /Type /Pages /Kids [3 0 R] /Count 1 >>
endobj
3 0 obj
<< /Type /Page /Parent 2 0 R /Annots [4 0 R] >>
endobj
4 0 obj
<< /Type /Annot /Subtype /Link /A << /S /URI /URI (http://malicious.com) >> >>
endobj
xref
0 5
trailer
<< /Size 5 /Root 1 0 R >>
startxref
300
%%EOF"""


@pytest.fixture
def sample_pdf_with_launch() -> bytes:
    """Generate PDF bytes containing launch action (should be rejected).

    Creates a PDF structure with launch action.
    """
    return b"""%PDF-1.4
1 0 obj
<< /Type /Catalog /Pages 2 0 R /OpenAction << /S /Launch /F (cmd.exe) >> >>
endobj
2 0 obj
<< /Type /Pages /Kids [] /Count 0 >>
endobj
xref
0 3
trailer
<< /Size 3 /Root 1 0 R >>
startxref
200
%%EOF"""


@pytest.fixture
def sample_encrypted_pdf() -> bytes:
    """Generate PDF bytes that appears encrypted (should be rejected).

    Creates a PDF structure with /Encrypt dictionary marker.
    """
    return b"""%PDF-1.4
1 0 obj
<< /Type /Catalog /Pages 2 0 R >>
endobj
2 0 obj
<< /Type /Pages /Kids [] /Count 0 >>
endobj
3 0 obj
<< /Filter /Standard /V 2 /Length 128 /R 3 /O (xxx) /U (yyy) /P -3904 >>
endobj
xref
0 4
trailer
<< /Size 4 /Root 1 0 R /Encrypt 3 0 R >>
startxref
250
%%EOF"""


@pytest.fixture
def normalized_rect() -> dict:
    """Sample normalized rectangle coordinates for testing.

    Represents a selection box in the middle of a page.
    """
    return {"x": 0.2, "y": 0.3, "width": 0.4, "height": 0.2}


@pytest.fixture
def page_dimensions() -> dict:
    """Standard US Letter page dimensions in pixels at 300 DPI."""
    return {"width": 2550, "height": 3300}  # 8.5" x 11" at 300 DPI
