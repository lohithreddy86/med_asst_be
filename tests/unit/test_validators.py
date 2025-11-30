"""Unit tests for PDF validation utilities.

Tests FR-006: Scan PDF structure for potentially malicious content.
Tests FR-007a: Reject password-protected PDFs.
Tests FR-002: Validate uploaded files are PDF format.
Tests FR-003: Reject files exceeding 10MB.

Per Constitution Principle VI: "Balanced Testing Strategy" - unit tests
are mandatory for all utilities.
"""

import pytest

from src.utils.validators import (
    scan_pdf_for_malicious_content,
    check_pdf_encrypted,
    validate_pdf_mime_type,
    validate_pdf_magic_bytes,
    validate_file_size,
    validate_pdf_security,
)


class TestScanPdfForMaliciousContent:
    """Tests for malicious content detection in PDFs."""

    def test_clean_pdf_passes(self, sample_pdf_bytes: bytes) -> None:
        """Test that a clean PDF passes security scan."""
        result = scan_pdf_for_malicious_content(sample_pdf_bytes)

        assert result["is_valid"] is True
        assert result["error"] is None

    def test_detects_javascript(self, sample_pdf_with_javascript: bytes) -> None:
        """Test detection of embedded JavaScript."""
        result = scan_pdf_for_malicious_content(sample_pdf_with_javascript)

        assert result["is_valid"] is False
        assert result["error"] is not None
        assert "javascript" in result["error"].lower()

    def test_detects_uri(self, sample_pdf_with_uri: bytes) -> None:
        """Test detection of external URI references."""
        result = scan_pdf_for_malicious_content(sample_pdf_with_uri)

        assert result["is_valid"] is False
        assert result["error"] is not None
        assert "url" in result["error"].lower()

    def test_detects_launch_action(self, sample_pdf_with_launch: bytes) -> None:
        """Test detection of launch actions."""
        result = scan_pdf_for_malicious_content(sample_pdf_with_launch)

        assert result["is_valid"] is False
        assert result["error"] is not None
        assert "launch" in result["error"].lower()

    def test_detects_js_short_form(self) -> None:
        """Test detection of /JS short form JavaScript."""
        pdf_with_js = b"%PDF-1.4\n/JS (alert('test'))\n%%EOF"
        result = scan_pdf_for_malicious_content(pdf_with_js)

        assert result["is_valid"] is False
        assert "javascript" in result["error"].lower()

    def test_detects_goto_remote(self) -> None:
        """Test detection of remote GoTo action."""
        pdf_with_goto_r = b"%PDF-1.4\n/GoToR /D (http://evil.com)\n%%EOF"
        result = scan_pdf_for_malicious_content(pdf_with_goto_r)

        assert result["is_valid"] is False
        assert "url" in result["error"].lower()

    def test_case_insensitive_detection(self) -> None:
        """Test that detection is case insensitive."""
        pdf_with_js_upper = b"%PDF-1.4\n/JAVASCRIPT (test)\n%%EOF"
        result = scan_pdf_for_malicious_content(pdf_with_js_upper)

        assert result["is_valid"] is False


class TestCheckPdfEncrypted:
    """Tests for PDF encryption detection."""

    def test_unencrypted_pdf_passes(self, sample_pdf_bytes: bytes) -> None:
        """Test that unencrypted PDF passes."""
        result = check_pdf_encrypted(sample_pdf_bytes)

        assert result["is_valid"] is True
        assert result["error"] is None

    def test_detects_encrypted_pdf(self, sample_encrypted_pdf: bytes) -> None:
        """Test detection of encrypted/password-protected PDF."""
        result = check_pdf_encrypted(sample_encrypted_pdf)

        assert result["is_valid"] is False
        assert result["error"] is not None
        assert "password" in result["error"].lower()

    def test_encrypt_dictionary_detection(self) -> None:
        """Test detection of /Encrypt dictionary."""
        pdf_with_encrypt = b"%PDF-1.4\n/Encrypt << /V 2 >>\n%%EOF"
        result = check_pdf_encrypted(pdf_with_encrypt)

        assert result["is_valid"] is False


class TestValidatePdfMimeType:
    """Tests for MIME type validation."""

    def test_valid_application_pdf(self) -> None:
        """Test standard application/pdf MIME type."""
        result = validate_pdf_mime_type("application/pdf")

        assert result["is_valid"] is True
        assert result["error"] is None

    def test_valid_application_x_pdf(self) -> None:
        """Test legacy application/x-pdf MIME type."""
        result = validate_pdf_mime_type("application/x-pdf")

        assert result["is_valid"] is True
        assert result["error"] is None

    def test_case_insensitive(self) -> None:
        """Test MIME type validation is case insensitive."""
        result = validate_pdf_mime_type("APPLICATION/PDF")

        assert result["is_valid"] is True

    def test_rejects_text_plain(self) -> None:
        """Test rejection of text/plain MIME type."""
        result = validate_pdf_mime_type("text/plain")

        assert result["is_valid"] is False
        assert result["error"] is not None
        assert "pdf" in result["error"].lower()

    def test_rejects_image_jpeg(self) -> None:
        """Test rejection of image MIME type."""
        result = validate_pdf_mime_type("image/jpeg")

        assert result["is_valid"] is False

    def test_rejects_none(self) -> None:
        """Test rejection when MIME type is None."""
        result = validate_pdf_mime_type(None)

        assert result["is_valid"] is False
        assert result["error"] is not None
        assert "missing" in result["error"].lower()

    def test_rejects_application_json(self) -> None:
        """Test rejection of application/json."""
        result = validate_pdf_mime_type("application/json")

        assert result["is_valid"] is False


class TestValidatePdfMagicBytes:
    """Tests for PDF magic bytes (file signature) validation."""

    def test_valid_pdf_signature(self, sample_pdf_bytes: bytes) -> None:
        """Test valid PDF signature passes."""
        result = validate_pdf_magic_bytes(sample_pdf_bytes)

        assert result["is_valid"] is True
        assert result["error"] is None

    def test_pdf_1_4_signature(self) -> None:
        """Test PDF 1.4 signature."""
        result = validate_pdf_magic_bytes(b"%PDF-1.4\nrest of content")

        assert result["is_valid"] is True

    def test_pdf_1_7_signature(self) -> None:
        """Test PDF 1.7 signature."""
        result = validate_pdf_magic_bytes(b"%PDF-1.7\nrest of content")

        assert result["is_valid"] is True

    def test_pdf_2_0_signature(self) -> None:
        """Test PDF 2.0 signature."""
        result = validate_pdf_magic_bytes(b"%PDF-2.0\nrest of content")

        assert result["is_valid"] is True

    def test_rejects_jpeg(self) -> None:
        """Test rejection of JPEG file."""
        jpeg_magic = b"\xff\xd8\xff\xe0\x00\x10JFIF"
        result = validate_pdf_magic_bytes(jpeg_magic)

        assert result["is_valid"] is False
        assert "signature" in result["error"].lower()

    def test_rejects_png(self) -> None:
        """Test rejection of PNG file."""
        png_magic = b"\x89PNG\r\n\x1a\n"
        result = validate_pdf_magic_bytes(png_magic)

        assert result["is_valid"] is False

    def test_rejects_zip(self) -> None:
        """Test rejection of ZIP file."""
        zip_magic = b"PK\x03\x04"
        result = validate_pdf_magic_bytes(zip_magic)

        assert result["is_valid"] is False

    def test_rejects_empty_file(self) -> None:
        """Test rejection of empty file."""
        result = validate_pdf_magic_bytes(b"")

        assert result["is_valid"] is False
        assert "small" in result["error"].lower()

    def test_rejects_too_short(self) -> None:
        """Test rejection of file shorter than magic bytes."""
        result = validate_pdf_magic_bytes(b"%PDF")

        assert result["is_valid"] is False

    def test_rejects_text_file(self) -> None:
        """Test rejection of plain text file."""
        result = validate_pdf_magic_bytes(b"Hello, this is a text file.")

        assert result["is_valid"] is False


class TestValidateFileSize:
    """Tests for file size validation."""

    def test_valid_small_file(self) -> None:
        """Test that small files pass."""
        result = validate_file_size(1024)  # 1KB

        assert result["is_valid"] is True
        assert result["error"] is None

    def test_valid_at_limit(self) -> None:
        """Test file exactly at 10MB limit."""
        result = validate_file_size(10 * 1024 * 1024)  # Exactly 10MB

        assert result["is_valid"] is True

    def test_rejects_over_limit(self) -> None:
        """Test rejection of files over 10MB."""
        result = validate_file_size(10 * 1024 * 1024 + 1)  # 10MB + 1 byte

        assert result["is_valid"] is False
        assert result["error"] is not None
        assert "10" in result["error"]  # Should mention the limit

    def test_rejects_large_file(self) -> None:
        """Test rejection of very large file."""
        result = validate_file_size(100 * 1024 * 1024)  # 100MB

        assert result["is_valid"] is False

    def test_rejects_empty_file(self) -> None:
        """Test rejection of empty file (0 bytes)."""
        result = validate_file_size(0)

        assert result["is_valid"] is False
        assert "empty" in result["error"].lower()

    def test_custom_limit(self) -> None:
        """Test with custom size limit."""
        result = validate_file_size(6 * 1024 * 1024, max_size_mb=5)  # 6MB with 5MB limit

        assert result["is_valid"] is False
        assert "5" in result["error"]


class TestValidatePdfSecurity:
    """Tests for comprehensive PDF security validation."""

    def test_clean_pdf_passes(self, sample_pdf_bytes: bytes) -> None:
        """Test that clean PDF passes all security checks."""
        result = validate_pdf_security(sample_pdf_bytes)

        assert result["is_valid"] is True
        assert result["error"] is None

    def test_rejects_non_pdf(self) -> None:
        """Test rejection of non-PDF file."""
        result = validate_pdf_security(b"This is not a PDF file")

        assert result["is_valid"] is False
        assert "signature" in result["error"].lower()

    def test_rejects_encrypted(self, sample_encrypted_pdf: bytes) -> None:
        """Test rejection of encrypted PDF."""
        result = validate_pdf_security(sample_encrypted_pdf)

        assert result["is_valid"] is False
        assert "password" in result["error"].lower()

    def test_rejects_javascript(self, sample_pdf_with_javascript: bytes) -> None:
        """Test rejection of PDF with JavaScript."""
        result = validate_pdf_security(sample_pdf_with_javascript)

        assert result["is_valid"] is False
        assert "javascript" in result["error"].lower()

    def test_rejects_uri(self, sample_pdf_with_uri: bytes) -> None:
        """Test rejection of PDF with external URIs."""
        result = validate_pdf_security(sample_pdf_with_uri)

        assert result["is_valid"] is False
        assert "url" in result["error"].lower()

    def test_rejects_launch(self, sample_pdf_with_launch: bytes) -> None:
        """Test rejection of PDF with launch actions."""
        result = validate_pdf_security(sample_pdf_with_launch)

        assert result["is_valid"] is False
        assert "launch" in result["error"].lower()

    def test_magic_bytes_checked_first(self) -> None:
        """Test that magic bytes are checked before other validations."""
        # Non-PDF with /JavaScript content - should fail on magic bytes
        non_pdf_with_js = b"NOT A PDF /JavaScript (test)"
        result = validate_pdf_security(non_pdf_with_js)

        assert result["is_valid"] is False
        # Should fail on signature, not JavaScript
        assert "signature" in result["error"].lower()
