"""PDF validation utilities.

Implements FR-006: System MUST scan PDF structure for potentially malicious content
(JavaScript, external URLs, launch actions).

Implements FR-007a: System MUST reject password-protected PDFs.
"""

import re
from typing import TypedDict


class ValidationResult(TypedDict):
    """Result of PDF validation check."""

    is_valid: bool
    error: str | None


# Patterns for detecting potentially malicious PDF content
# These patterns match common PDF keywords that indicate embedded actions

# JavaScript patterns - embedded scripts that could execute malicious code
JAVASCRIPT_PATTERNS = [
    rb"/JavaScript\s",  # JavaScript action type
    rb"/JS\s",  # Short form JavaScript reference
    rb"/OpenAction\s*<<.*?/S\s*/JavaScript",  # Open action with JavaScript
]

# URI patterns - external URLs that could phone home or redirect
URI_PATTERNS = [
    rb"/URI\s*\(",  # URI action with parentheses
    rb"/URI\s*<",  # URI action with hex string
    rb"/GoToR\s",  # Remote go-to action
    rb"/GoToE\s",  # Embedded go-to action
]

# Launch patterns - actions that could execute external programs
LAUNCH_PATTERNS = [
    rb"/Launch\s",  # Launch action
    rb"/F\s*\(.*?\)",  # File specification (potential launch target)
    rb"/Win\s*<<",  # Windows-specific launch parameters
]


def scan_pdf_for_malicious_content(pdf_bytes: bytes) -> ValidationResult:
    """Scan PDF bytes for potentially malicious content.

    Checks for:
    - Embedded JavaScript
    - External URI references
    - Launch actions (external program execution)

    Args:
        pdf_bytes: Raw PDF file content as bytes

    Returns:
        ValidationResult with is_valid=False and error message if malicious
        content detected, otherwise is_valid=True and error=None.

    Note:
        This is a heuristic scan based on common PDF malware patterns.
        It may have false positives for legitimate PDFs with interactive features.
        Medical documents typically should not contain any of these features.
    """
    # Check for JavaScript
    for pattern in JAVASCRIPT_PATTERNS:
        if re.search(pattern, pdf_bytes, re.IGNORECASE | re.DOTALL):
            return {
                "is_valid": False,
                "error": "PDF contains embedded JavaScript which is not allowed for security reasons",
            }

    # Check for external URIs
    for pattern in URI_PATTERNS:
        if re.search(pattern, pdf_bytes, re.IGNORECASE | re.DOTALL):
            return {
                "is_valid": False,
                "error": "PDF contains external URL references which are not allowed for security reasons",
            }

    # Check for launch actions
    for pattern in LAUNCH_PATTERNS:
        if re.search(pattern, pdf_bytes, re.IGNORECASE | re.DOTALL):
            return {
                "is_valid": False,
                "error": "PDF contains launch actions which are not allowed for security reasons",
            }

    return {"is_valid": True, "error": None}


def check_pdf_encrypted(pdf_bytes: bytes) -> ValidationResult:
    """Check if PDF is password-protected/encrypted.

    Per FR-007a: System MUST reject password-protected PDFs.

    Args:
        pdf_bytes: Raw PDF file content as bytes

    Returns:
        ValidationResult with is_valid=False if encrypted, True otherwise.
    """
    # Check for /Encrypt dictionary in PDF - indicates encryption
    if re.search(rb"/Encrypt\s", pdf_bytes):
        return {
            "is_valid": False,
            "error": "Password-protected PDFs are not supported",
        }

    return {"is_valid": True, "error": None}


def validate_pdf_mime_type(content_type: str | None) -> ValidationResult:
    """Validate that the uploaded file has PDF MIME type.

    Per FR-002: System MUST validate uploaded files are PDF format.

    Args:
        content_type: MIME type from upload request

    Returns:
        ValidationResult indicating if MIME type is valid PDF.
    """
    valid_mime_types = ["application/pdf", "application/x-pdf"]

    if content_type is None:
        return {
            "is_valid": False,
            "error": "Missing content type. Only PDF files are accepted.",
        }

    if content_type.lower() not in valid_mime_types:
        return {
            "is_valid": False,
            "error": f"Invalid file type: {content_type}. Only PDF files are accepted.",
        }

    return {"is_valid": True, "error": None}


def validate_pdf_magic_bytes(pdf_bytes: bytes) -> ValidationResult:
    """Validate PDF by checking magic bytes (file signature).

    PDF files must start with %PDF- signature.

    Args:
        pdf_bytes: Raw file content

    Returns:
        ValidationResult indicating if file has valid PDF signature.
    """
    if len(pdf_bytes) < 5:
        return {
            "is_valid": False,
            "error": "File too small to be a valid PDF",
        }

    # PDF magic bytes: %PDF-
    if not pdf_bytes[:5] == b"%PDF-":
        return {
            "is_valid": False,
            "error": "Invalid PDF format. File does not have valid PDF signature.",
        }

    return {"is_valid": True, "error": None}


def validate_file_size(size_bytes: int, max_size_mb: int = 10) -> ValidationResult:
    """Validate file size against maximum limit.

    Per FR-003: System MUST reject files exceeding 10MB.

    Args:
        size_bytes: File size in bytes
        max_size_mb: Maximum allowed size in megabytes (default: 10)

    Returns:
        ValidationResult indicating if file size is acceptable.
    """
    max_bytes = max_size_mb * 1024 * 1024

    if size_bytes > max_bytes:
        return {
            "is_valid": False,
            "error": f"File exceeds {max_size_mb} MB limit",
        }

    if size_bytes == 0:
        return {
            "is_valid": False,
            "error": "File is empty",
        }

    return {"is_valid": True, "error": None}


def validate_pdf_security(pdf_bytes: bytes) -> ValidationResult:
    """Perform comprehensive PDF security validation.

    Combines all security checks:
    1. Magic bytes validation
    2. Encryption/password check
    3. Malicious content scan

    Args:
        pdf_bytes: Raw PDF file content

    Returns:
        ValidationResult with first failed check or success.
    """
    # Check magic bytes first
    result = validate_pdf_magic_bytes(pdf_bytes)
    if not result["is_valid"]:
        return result

    # Check for encryption
    result = check_pdf_encrypted(pdf_bytes)
    if not result["is_valid"]:
        return result

    # Scan for malicious content
    result = scan_pdf_for_malicious_content(pdf_bytes)
    if not result["is_valid"]:
        return result

    return {"is_valid": True, "error": None}
