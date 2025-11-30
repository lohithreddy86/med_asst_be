# Feature Specification: Medical Document OCR Backend API

**Feature Branch**: `001-ocr-backend-api`
**Created**: 2025-11-30
**Status**: Draft
**Input**: User description: "Medical Document OCR Backend API for PDF upload, text extraction via OCR, and AI-powered summarization based on backend_readme.md and ocr_readme.md"

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Upload Medical PDF Document (Priority: P1)

A medical associate needs to upload a PDF document containing patient records, prescriptions, or treatment plans to the system for subsequent text extraction. The system must securely receive the file, validate it, and provide a reference identifier for future operations.

**Why this priority**: This is the foundational capability - no other feature works without the ability to first upload and store documents. It establishes the data pipeline entry point.

**Independent Test**: Can be fully tested by uploading a valid PDF and receiving a document identifier. Delivers immediate value by confirming the system can receive and store medical documents.

**Acceptance Scenarios**:

1. **Given** a medical associate has a PDF document (≤10MB), **When** they upload it through the system, **Then** they receive a unique document identifier, original filename, file size, and page count within 3 seconds.

2. **Given** a medical associate attempts to upload a non-PDF file, **When** the system processes the request, **Then** they receive a clear error message indicating only PDF files are accepted.

3. **Given** a medical associate uploads a PDF larger than 10MB, **When** the system processes the request, **Then** they receive an error message about the file size limit.

4. **Given** a PDF contains potentially unsafe content (embedded JavaScript, launch actions), **When** the system processes it, **Then** the upload is rejected with a security warning.

---

### User Story 2 - Extract Text from PDF Region (Priority: P2)

A medical associate viewing a PDF in the frontend draws a rectangular selection around a specific area (e.g., a diagnosis, medication list, or vital signs) and requests text extraction. The system performs OCR on that exact region and returns the extracted text.

**Why this priority**: Text extraction is the core value proposition - enabling digital capture of specific information from scanned medical documents. Depends on P1 (upload) but delivers the primary user benefit.

**Independent Test**: Can be fully tested by uploading a PDF, then requesting OCR on a specific region with coordinates. Delivers value by returning accurate text from the selected area.

**Acceptance Scenarios**:

1. **Given** a previously uploaded PDF with identifier, **When** the associate specifies a page number and rectangular region (normalized coordinates 0-1), **Then** the system returns extracted text within 1.5 seconds.

2. **Given** a valid document identifier and region coordinates, **When** the selected area contains printed text, **Then** the OCR returns accurate text preserving line breaks and structure.

3. **Given** an invalid or expired document identifier, **When** text extraction is requested, **Then** the system returns a "document not found" error.

4. **Given** coordinates outside valid range (negative or >1), **When** extraction is requested, **Then** the system returns a validation error explaining the coordinate requirements.

5. **Given** a page number beyond the document's page count, **When** extraction is requested, **Then** the system returns an error indicating the valid page range.

---

### User Story 3 - Summarize Extracted Texts (Priority: P3)

A medical associate has extracted multiple text snippets from various regions of one or more documents. They want to generate a cohesive summary that highlights key medical information (diagnoses, medications, vital signs, treatment plans).

**Why this priority**: Summarization adds intelligence layer on top of extraction. Requires extracted texts to be useful, making it dependent on P2. Provides significant time savings for medical staff reviewing patient information.

**Independent Test**: Can be fully tested by providing an array of text strings and receiving an AI-generated medical summary. Delivers value by condensing multiple text extracts into actionable clinical information.

**Acceptance Scenarios**:

1. **Given** an array of extracted text strings, **When** summarization is requested, **Then** the system returns a coherent summary focusing on key medical information within 5 seconds.

2. **Given** short input text (<500 words total), **When** summarized, **Then** the summary is approximately 20-30% of the original length.

3. **Given** medium input text (500-2000 words), **When** summarized, **Then** the summary is approximately 200-400 words.

4. **Given** long input text (>2000 words), **When** summarized, **Then** the summary is approximately 400-600 words.

5. **Given** an empty array or array with only empty strings, **When** summarization is requested, **Then** the system returns an appropriate error message.

---

### User Story 4 - System Health Monitoring (Priority: P4)

Operations staff need to verify the API service is running correctly, including checking model availability and system resources. This enables health checks from load balancers and monitoring systems.

**Why this priority**: Essential for production operations but not part of core user workflow. Supports reliability and observability requirements.

**Independent Test**: Can be tested by calling the health endpoint and verifying response structure. Delivers value by enabling automated health monitoring.

**Acceptance Scenarios**:

1. **Given** the API service is running normally, **When** the health endpoint is called, **Then** it returns healthy status with timestamp within 100ms.

2. **Given** the OCR model is loaded, **When** the health endpoint is called, **Then** the response indicates model readiness and GPU availability status.

---

### User Story 5 - Document Lifecycle Management (Priority: P5)

Medical associates or automated cleanup processes need to check if a document still exists and optionally delete it before the automatic expiration (TTL). This supports data minimization and explicit cleanup workflows.

**Why this priority**: Supporting feature for document management. Nice-to-have for explicit control over document lifecycle beyond automatic TTL-based cleanup.

**Independent Test**: Can be tested by uploading a document, checking its info, then deleting it and confirming removal. Delivers value by providing explicit document lifecycle control.

**Acceptance Scenarios**:

1. **Given** a valid document identifier, **When** document info is requested, **Then** the system returns metadata including filename, size, page count, and upload timestamp.

2. **Given** a valid document identifier, **When** deletion is requested, **Then** the document is removed and subsequent access attempts return "not found."

3. **Given** an invalid document identifier, **When** info or deletion is requested, **Then** the system returns a "document not found" error.

---

### Edge Cases

- What happens when a document's TTL expires during an OCR operation? The system completes the in-progress operation; subsequent requests fail with "document not found."
- How does the system handle concurrent OCR requests on the same document? Requests are processed independently; document availability is checked per-request.
- What happens when the OCR model encounters handwritten text? Best-effort extraction with potentially reduced accuracy; no special error returned.
- How does the system handle PDFs with mixed orientations or rotated pages? The OCR model includes rotation detection and automatic correction.
- What happens when the summarization service is temporarily unavailable? Returns "service unavailable" error immediately with no automatic failover; user may retry manually.
- How does the system handle extremely small selection regions? Accepts and processes the request; may return empty text if region contains no readable content.
- What happens when a password-protected PDF is uploaded? System rejects with 400 error: "Password-protected PDFs are not supported."
- What happens when an image-only PDF (no extractable text layers) is uploaded? System accepts it; OCR will extract text from rendered images. No special handling required.
- What happens when storage directory is full or inaccessible? System returns 503 error: "Storage service temporarily unavailable" and logs the storage error (without file content).
- What happens when upload connection drops mid-transfer? Partial files are discarded; no document entry created. Client receives connection error.
- What happens when OCR model fails to initialize at startup? Service starts in degraded mode; health endpoint reports model_loaded=false; OCR requests return 503 error.
- What happens when storage index file is corrupted? System rebuilds index from filesystem on startup; orphaned files without index entries are cleaned up.
- What happens when Ollama service is not running? Summarization requests return 503 error: "Summarization service unavailable. Ensure Ollama is running."

## Requirements *(mandatory)*

### Functional Requirements

**Document Upload**
- **FR-001**: System MUST accept PDF file uploads via multipart/form-data
- **FR-002**: System MUST validate uploaded files are PDF format (MIME type application/pdf)
- **FR-003**: System MUST reject files exceeding 10MB with error: "File exceeds 10 MB limit"
- **FR-004**: System MUST generate unique identifier (UUID v4) for each uploaded document
- **FR-005**: System MUST extract and return page count from uploaded PDFs
- **FR-006**: System MUST scan PDF structure for potentially malicious content (JavaScript, external URLs, launch actions)
- **FR-007**: System MUST store uploaded documents with configurable TTL (default: 1 hour)
- **FR-007a**: System MUST reject password-protected PDFs with error: "Password-protected PDFs are not supported"

**Text Extraction (OCR)**
- **FR-008**: System MUST accept OCR requests with document identifier, page number, and region coordinates
- **FR-009**: System MUST validate page number is within document's actual page range (1-indexed)
- **FR-010**: System MUST validate region coordinates are normalized values between 0 and 1
- **FR-011**: System MUST validate region bounds (x + width ≤ 1, y + height ≤ 1)
- **FR-012**: System MUST convert PDF pages to images at sufficient resolution for accurate OCR (300 DPI)
- **FR-013**: System MUST convert normalized coordinates from PDF coordinate system (origin bottom-left) to image coordinates (origin top-left)
- **FR-014**: System MUST perform OCR on the cropped image region and return extracted text
- **FR-015**: System MUST return unique identifier for each OCR result

**Summarization**
- **FR-016**: System MUST accept an array of text strings for summarization (maximum total input: 50,000 characters)
- **FR-016a**: System MUST reject summarization requests exceeding 50,000 characters with error: "Input text exceeds maximum length of 50,000 characters"
- **FR-017**: System MUST filter out empty strings before processing
- **FR-018**: System MUST generate summaries using AI/LLM with focus on medical content categories: diagnoses, medications, dosages, vital signs, lab results, treatment plans, allergies, and patient history
- **FR-019**: System MUST adapt summary length based on input length (shorter inputs get proportionally shorter summaries)
- **FR-020**: System MUST include timestamp and model version in summarization response
- **FR-020a**: System MUST verify Ollama service availability before processing and return 503 if unavailable

**Health & Lifecycle**
- **FR-021**: System MUST provide health check endpoint reporting service status, model readiness, and GPU availability
- **FR-021a**: System MUST report Ollama service connectivity status in health check
- **FR-022**: System MUST provide endpoint to retrieve document metadata by identifier
- **FR-023**: System MUST provide endpoint to delete documents by identifier
- **FR-024**: System MUST automatically clean up documents after TTL expiration (cleanup runs every 60 seconds)
- **FR-024a**: System MUST remove expired documents within 5 minutes of TTL expiration

**Security & Error Handling**
- **FR-025**: System MUST return consistent error response format: `{"error": "<message>"}` with appropriate HTTP status codes
- **FR-025a**: Error status code mapping: 400 (validation errors), 404 (not found), 429 (rate limited), 500 (server errors), 503 (service unavailable)
- **FR-026**: System MUST implement CORS with configurable allowed origins
- **FR-027**: System MUST implement rate limiting per endpoint (upload: 10/min, OCR: 60/min, summarize: 10/min)
- **FR-027a**: Rate limit exceeded responses MUST include Retry-After header
- **FR-028**: System MUST NOT log file contents, extracted text, or any patient information
- **FR-028a**: System MUST log requests with: timestamp, endpoint, HTTP method, response status, processing time (in structured JSON format)
- **FR-029**: System MUST NOT persist sensitive data beyond configured TTL
- **FR-030**: System MUST handle storage failures gracefully, returning 503 with error: "Storage service temporarily unavailable"

### Key Entities

- **PDF Document**: Represents an uploaded PDF file. Key attributes: unique identifier, original filename, file size in bytes, page count, upload timestamp, expiration timestamp, stored content reference.

- **OCR Request**: Represents a text extraction request. Key attributes: document identifier, target page number (1-indexed), region rectangle (x, y, width, height as normalized 0-1 values).

- **OCR Result**: Represents extracted text from a region. Key attributes: unique identifier, extracted text content, optional image reference for debugging.

- **Summary Request**: Represents a summarization request. Key attributes: array of text strings to summarize.

- **Summary Result**: Represents generated summary. Key attributes: summary text, generation timestamp, AI model version used.

## Success Criteria *(mandatory)*

### Measurable Outcomes

**Performance (p95 targets)**
- **SC-001**: Medical associates can upload a 10MB PDF and receive confirmation within 3 seconds (p95)
- **SC-002**: Medical associates can extract text from a selected document region within 1.5 seconds (p95)
- **SC-003**: Medical associates can generate a summary of extracted texts within 5 seconds (p95)
- **SC-004**: System health checks respond within 100 milliseconds (p99)

**Quality**
- **SC-005**: 95% of OCR extractions from printed medical documents (standard fonts, 10pt+, good contrast) produce accurate, readable text. Measured by character-level accuracy against manually verified ground truth samples.
- **SC-006**: Generated summaries correctly identify and highlight key medical information (diagnoses, medications, vitals, treatment plans) in 90% of cases. Measured by presence of all key categories from source text in summary output.

**Reliability**
- **SC-007**: All uploaded documents are automatically removed within 5 minutes of TTL expiration
- **SC-008**: System handles 10 concurrent document uploads without degradation (response time ≤2x single-request baseline)
- **SC-009**: System handles 60 concurrent OCR requests per minute without degradation

**Security & Compliance**
- **SC-010**: Zero instances of patient data appearing in system logs over any monitoring period
- **SC-011**: 100% of invalid inputs receive appropriate error messages with actionable guidance

**User Experience**
- **SC-012**: Medical associates complete the full workflow (upload → extract → summarize) in under 2 minutes for typical documents (5-page PDF, 3 regions extracted)

## Non-Functional Requirements

### System Prerequisites

- **NFR-001**: System MUST run on Linux (Ubuntu 22.04 or compatible)
- **NFR-002**: System MUST have access to NVIDIA GPU with minimum 16GB VRAM (24GB+ recommended)
- **NFR-003**: System MUST have minimum 32GB system RAM (64GB recommended)
- **NFR-004**: Storage directory MUST have minimum 10GB free space for PDF storage
- **NFR-005**: Ollama service MUST be running and accessible at configured endpoint before API startup
- **NFR-006**: olmOCR-2-7B model MUST be pre-downloaded to HuggingFace cache

### Operational Requirements

- **NFR-007**: System MUST start in degraded mode if OCR model fails to load (health reports model_loaded=false)
- **NFR-008**: System MUST rebuild storage index from filesystem if index file is corrupted or missing
- **NFR-009**: System MUST use structured JSON logging format for all operational logs

## Assumptions

The following assumptions were made based on industry standards and the provided documentation:

1. **Authentication**: The frontend handles user authentication; the backend API operates within an authenticated session context (CSRF tokens for protection).

2. **Document Retention**: Default TTL of 1 hour is appropriate for session-based workflows; configurable via environment.

3. **OCR Model**: The olmOCR-2-7B model is pre-loaded and available; model loading happens at service startup, not per-request.

4. **Summarization Provider**: Ollama with gpt-oss 120b model running locally; configured via environment variables.

5. **Storage Backend**: Local filesystem storage at `/home/dlvaayuai/storage/med_asst/pdf_store` for MVP; Redis or S3 available as future options.

6. **Frontend Coordinate System**: Frontend uses PDF coordinate system (origin bottom-left, Y-up) for region selection.

7. **Concurrent Users**: System designed for departmental use (tens of concurrent users), not enterprise-wide scale.

8. **Document Types**: Primarily printed medical documents; handwritten content may have reduced OCR accuracy.

9. **Language**: Primary language is English; multilingual support available but not primary focus.

10. **Network**: Frontend and backend communicate over HTTPS in production; localhost allowed for development.

## Clarifications

### Session 2025-11-30

- Q: Which storage backend should be the primary implementation target for MVP? → A: Local filesystem storage at `/home/dlvaayuai/storage/med_asst/pdf_store`
- Q: Should the system attempt automatic failover between summarization providers? → A: No, immediate error with no failover (simpler MVP approach)
- Q: Which AI provider should be configured as the primary summarization service? → A: Ollama with gpt-oss 120b model (local deployment)
