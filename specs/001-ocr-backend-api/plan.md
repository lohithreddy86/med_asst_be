# Implementation Plan: Medical Document OCR Backend API

**Branch**: `001-ocr-backend-api` | **Date**: 2025-11-30 | **Spec**: [spec.md](./spec.md)
**Input**: Feature specification from `/specs/001-ocr-backend-api/spec.md`

## Summary

Build a FastAPI-based backend service that enables medical associates to upload PDF documents, extract text from selected regions using the olmOCR-2-7B model, and generate AI-powered summaries of extracted content using Ollama with gpt-oss 120b. The system prioritizes security (PHI handling), performance (sub-2-second OCR), and data minimization (TTL-based cleanup).

## Technical Context

**Language/Version**: Python 3.11+
**Primary Dependencies**: FastAPI, transformers, pypdfium2, Pillow, python-multipart, pydantic
**Storage**: Local filesystem at `/home/dlvaayuai/storage/med_asst/pdf_store` with JSON metadata index
**Testing**: pytest with pytest-asyncio for async endpoint testing
**Target Platform**: Linux server (Ubuntu 22.04) with NVIDIA GPU (RTX A6000)
**Project Type**: Single backend API project
**Performance Goals**: Upload <3s, OCR <1.5s, Summarize <5s, Health <100ms
**Constraints**: GPU memory ~15-18GB for OCR model, no PHI in logs, TTL-based document cleanup
**Scale/Scope**: Departmental use (tens of concurrent users), 60 OCR requests/minute

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Requirement | Status | Implementation Notes |
|-----------|-------------|--------|---------------------|
| **I. Security & Data Privacy** | No PHI persistence beyond TTL | PASS | Filesystem storage with TTL tracking, cleanup service |
| | No sensitive data in logs | PASS | Structured logging excludes file content/extracted text |
| | HTTPS in production | PASS | Uvicorn with SSL configuration |
| | Rate limiting | PASS | slowapi or custom middleware |
| | CSRF validation | PASS | Middleware for POST/DELETE requests |
| | Input sanitization | PASS | Pydantic validation on all inputs |
| **II. API-First Architecture** | REST with JSON responses | PASS | FastAPI with Pydantic response models |
| | Standardized errors | PASS | Custom exception handlers with error format |
| | CORS whitelist | PASS | CORSMiddleware with explicit origins |
| | multipart/form-data for uploads | PASS | FastAPI UploadFile handling |
| **III. Performance Standards** | Upload <3s | PASS | Async file I/O, streaming to disk |
| | OCR <1.5s | PASS | Pre-loaded model, 300 DPI rendering |
| | Summarize <5s | PASS | Ollama local inference |
| | Health <100ms | PASS | Simple status check, no heavy operations |
| | Model loaded at startup | PASS | Lifespan context manager |
| **IV. Input Validation** | PDF MIME/size/safety validation | PASS | Pydantic + custom validators |
| | OCR coordinate validation | PASS | Pydantic Field constraints (0-1 range) |
| | Summarization array validation | PASS | Pydantic with min_length constraint |
| | Human-readable errors | PASS | HTTPException with detail messages |
| **V. Observability** | Request logging (no PHI) | PASS | Structured logging middleware |
| | Health endpoint with model status | PASS | Dedicated /api/health endpoint |
| | Processing time in responses | PASS | Response model includes timing |
| **VI. Testing Discipline** | Unit tests for coordinate conversion | PASS | pytest parametrized tests |
| | Unit tests for validation | PASS | pytest with mock inputs |
| | Integration tests for workflow | PASS | pytest-asyncio with TestClient |
| | Mock model inference | PASS | Fixture-based model mocking |
| | Contract tests | PASS | OpenAPI schema validation |

**Gate Status: PASS** - All constitution principles satisfied by design.

## Project Structure

### Documentation (this feature)

```text
specs/001-ocr-backend-api/
├── plan.md              # This file
├── research.md          # Phase 0 output
├── data-model.md        # Phase 1 output
├── quickstart.md        # Phase 1 output
├── contracts/           # Phase 1 output (OpenAPI spec)
└── tasks.md             # Phase 2 output (/speckit.tasks command)
```

### Source Code (repository root)

```text
src/
├── __init__.py
├── main.py              # FastAPI application entry point
├── config.py            # Environment configuration
├── models/
│   ├── __init__.py
│   ├── pdf_document.py  # PDF document entity
│   ├── ocr.py           # OCR request/response models
│   └── summary.py       # Summary request/response models
├── services/
│   ├── __init__.py
│   ├── storage.py       # Filesystem storage service
│   ├── pdf_processor.py # PDF validation and page extraction
│   ├── ocr_service.py   # olmOCR model inference
│   └── summarizer.py    # Ollama summarization service
├── api/
│   ├── __init__.py
│   ├── routes/
│   │   ├── __init__.py
│   │   ├── upload.py    # POST /api/upload-pdf
│   │   ├── ocr.py       # POST /api/snip-crop
│   │   ├── summarize.py # POST /api/summarize
│   │   ├── health.py    # GET /api/health
│   │   └── pdf.py       # GET/DELETE /api/pdf/:id
│   ├── middleware/
│   │   ├── __init__.py
│   │   ├── logging.py   # Request/response logging (no PHI)
│   │   ├── rate_limit.py # Rate limiting middleware
│   │   └── cors.py      # CORS configuration
│   └── errors.py        # Exception handlers
└── utils/
    ├── __init__.py
    ├── coordinates.py   # PDF to image coordinate conversion
    └── validators.py    # PDF safety validation

tests/
├── __init__.py
├── conftest.py          # Shared fixtures
├── contract/
│   ├── __init__.py
│   └── test_api_contracts.py
├── integration/
│   ├── __init__.py
│   └── test_workflow.py # Upload → OCR → Summarize flow
└── unit/
    ├── __init__.py
    ├── test_coordinates.py
    ├── test_validators.py
    └── test_storage.py
```

**Structure Decision**: Single backend API project with clear separation between API routes, business services, and data models. This structure aligns with FastAPI best practices and supports the constitution's requirements for testability and maintainability.

## Complexity Tracking

> No constitution violations requiring justification. Design fully compliant.

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|-------------------------------------|
| N/A | - | - |
