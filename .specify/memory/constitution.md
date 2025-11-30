<!--
=============================================================================
SYNC IMPACT REPORT
=============================================================================
Version Change: 1.0.0 → 1.1.0 (MINOR - Added Ollama as summarization provider)

Modified Principles: None

Added Sections:
- Ollama as approved summarization provider in Technology Stack
- OLLAMA_BASE_URL environment variable
- SUMMARIZATION_PROVIDER environment variable

Removed Sections: None

Templates Requiring Updates: None (spec already uses Ollama)

Deferred Items: None

Previous Version History:
- 0.0.0 → 1.0.0: Initial constitution establishment
=============================================================================
-->

# Medical Document OCR Backend Constitution

## Core Principles

### I. Security & Data Privacy

All code handling medical documents MUST treat data as sensitive PHI (Protected Health Information).

**Non-Negotiable Rules:**
- System MUST NOT persist uploaded PDFs beyond session TTL (default: 1 hour)
- System MUST NOT log extracted text content or file contents
- System MUST enforce HTTPS in production environments
- System MUST implement rate limiting on all endpoints
- System MUST validate CSRF tokens on state-changing requests (POST/DELETE)
- System MUST sanitize all user inputs before processing

**Rationale:** Medical documents contain sensitive patient data subject to regulatory requirements. Data minimization and secure handling reduce breach risk and liability.

### II. API-First Architecture

The backend serves as a stateless API layer between the React frontend and processing services.

**Non-Negotiable Rules:**
- All endpoints MUST follow REST conventions with consistent JSON responses
- All endpoints MUST return standardized error responses with appropriate HTTP status codes
- CORS configuration MUST explicitly whitelist allowed origins (no wildcards in production)
- API responses MUST include required fields as specified in the API contract
- File uploads MUST use multipart/form-data; JSON payloads for all other requests

**Rationale:** Consistent API design enables frontend integration, simplifies debugging, and supports future client implementations.

### III. Performance Standards

The system MUST meet defined response time targets for acceptable user experience.

**Non-Negotiable Rules:**
- `/api/upload-pdf`: Response MUST complete within 3 seconds for 10MB files
- `/api/snip-crop`: Response MUST complete within 1.5 seconds for typical text regions
- `/api/summarize`: Response MUST complete within 5 seconds for medium-length input
- `/api/health`: Response MUST complete within 100ms
- OCR model MUST be loaded once at startup, not per-request

**Rationale:** Medical professionals have limited time; slow responses reduce adoption and productivity.

### IV. Input Validation & Error Handling

All external input MUST be validated before processing; failures MUST produce actionable errors.

**Non-Negotiable Rules:**
- PDF uploads MUST validate: MIME type (application/pdf), file size (≤10MB), structure safety
- OCR requests MUST validate: pdf_id existence, page bounds, coordinate ranges (0-1)
- Summarization requests MUST validate: non-empty texts array, string element types
- Error responses MUST include: error field with human-readable message
- System MUST NOT expose stack traces or internal paths in production error responses

**Rationale:** Proper validation prevents malformed data from causing failures; clear errors enable debugging without exposing internals.

### V. Observability & Debugging

System behavior MUST be observable without logging sensitive content.

**Non-Negotiable Rules:**
- All requests MUST be logged with: timestamp, endpoint, response status, processing time
- Logs MUST NOT contain: PDF content, extracted text, file bytes, patient information
- Health endpoint MUST report: service status, model loaded state, GPU availability
- Processing time MUST be included in relevant API responses

**Rationale:** Observability enables troubleshooting and performance monitoring while maintaining data privacy.

### VI. Testing Discipline

Code changes MUST be validated through appropriate testing before deployment.

**Non-Negotiable Rules:**
- Unit tests MUST cover coordinate conversion logic
- Unit tests MUST cover input validation for all endpoints
- Integration tests MUST verify the upload → OCR → summarize flow
- Tests MUST NOT require GPU resources (mock model inference for unit tests)
- Contract tests MUST validate API response shapes match specification

**Rationale:** Medical applications require high reliability; automated tests catch regressions before they reach users.

## Technology Stack & Constraints

### Required Stack

| Component | Specification |
|-----------|---------------|
| **Language** | Python 3.11+ |
| **Framework** | FastAPI |
| **OCR Model** | allenai/olmOCR-2-7B-1025 via transformers |
| **PDF Processing** | pypdfium2 for rendering, pdf2image as fallback |
| **Image Processing** | Pillow (PIL) |
| **Summarization** | Ollama (local), OpenAI GPT-4, or Claude API |
| **ASGI Server** | Uvicorn |

### System Dependencies

| Component | Ubuntu/Debian | Purpose |
|-----------|---------------|---------|
| Tesseract | tesseract-ocr | Fallback OCR engine |
| Poppler | poppler-utils | PDF rendering |

### Storage Options (Choose One Per Deployment)

1. **In-Memory** (Development): Simple dict storage, data lost on restart
2. **Redis** (Recommended Production): TTL support, horizontal scaling
3. **S3/MinIO** (Large Files): Durable storage for high-volume deployments

### Hardware Requirements (OCR Service)

| Component | Minimum | Recommended |
|-----------|---------|-------------|
| GPU VRAM | 16GB | 24GB+ |
| System RAM | 32GB | 64GB |
| Storage | 50GB | 100GB |

## Development Workflow

### Code Review Gates

All pull requests MUST pass:
1. **Constitution Compliance**: No violations of principles I-VI
2. **Input Validation**: All new endpoints include validation
3. **Error Handling**: Appropriate error responses defined
4. **No Sensitive Logging**: Review for accidental data exposure
5. **Performance**: New endpoints document expected response times

### Environment Configuration

Required environment variables:
- `SUMMARIZATION_PROVIDER`: ollama | openai | anthropic
- `SUMMARIZATION_API_KEY`: OpenAI/Anthropic API key (not required for Ollama)
- `SUMMARIZATION_MODEL`: Model identifier (e.g., gpt-oss:120b, gpt-4-turbo)
- `OLLAMA_BASE_URL`: Ollama endpoint (default: http://localhost:11434)
- `STORAGE_TYPE`: memory | redis | s3
- `CORS_ORIGINS`: Comma-separated allowed origins
- `PDF_TTL_SECONDS`: Document retention period (default: 3600)

### Deployment Checklist

- [ ] HTTPS configured with valid certificate
- [ ] CORS restricted to production domain
- [ ] Rate limiting enabled
- [ ] Storage backend configured
- [ ] Health monitoring configured
- [ ] No debug mode in production

## Governance

This constitution governs all development on the Medical Document OCR Backend.

**Amendment Process:**
1. Propose change with rationale in pull request
2. Document impact on existing code
3. Update dependent templates if principles change
4. Increment version according to semantic versioning

**Compliance:**
- All code reviews MUST verify constitution compliance
- Violations MUST be documented in Complexity Tracking if justified
- Unjustified violations MUST be resolved before merge

**Version Policy:**
- MAJOR: Principle removal or incompatible redefinition
- MINOR: New principle or expanded guidance
- PATCH: Clarification or typo fix

**Version**: 1.1.0 | **Ratified**: 2025-11-30 | **Last Amended**: 2025-11-30
