# Data Model: Medical Document OCR Backend API

**Date**: 2025-11-30
**Branch**: `001-ocr-backend-api`

## Entity Overview

```
┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│  PDFDocument    │────▶│   OCRRequest    │────▶│   OCRResult     │
│  (stored)       │     │   (transient)   │     │   (transient)   │
└─────────────────┘     └─────────────────┘     └─────────────────┘
                                                        │
                                                        ▼
                        ┌─────────────────┐     ┌─────────────────┐
                        │ SummaryRequest  │────▶│  SummaryResult  │
                        │  (transient)    │     │   (transient)   │
                        └─────────────────┘     └─────────────────┘
```

## Entities

### PDFDocument

Represents an uploaded PDF file stored in the system.

| Field | Type | Constraints | Description |
|-------|------|-------------|-------------|
| pdf_id | UUID (string) | Primary key, UUID v4 | Unique identifier for the document |
| filename | string | Max 255 chars, sanitized | Original filename from upload |
| size | integer | > 0, ≤ 10,485,760 | File size in bytes |
| page_count | integer | ≥ 1 | Number of pages in the PDF |
| uploaded_at | datetime | ISO 8601 UTC | When the document was uploaded |
| expires_at | datetime | ISO 8601 UTC | When the document will be deleted (uploaded_at + TTL) |
| file_path | string | Internal only | Filesystem path to stored PDF |

**Validation Rules**:
- `filename`: Must not contain path separators or null bytes
- `size`: Strictly enforced at upload time
- `page_count`: Extracted from PDF, must be positive integer
- `expires_at`: Calculated as `uploaded_at + PDF_TTL_SECONDS`

**State Transitions**:
```
[Created] ──upload──▶ [Active] ──TTL expires──▶ [Deleted]
                          │
                          └──manual delete──▶ [Deleted]
```

**Storage Format** (JSON index entry):
```json
{
  "pdf_id": "550e8400-e29b-41d4-a716-446655440000",
  "filename": "patient_records.pdf",
  "size": 2456789,
  "page_count": 15,
  "uploaded_at": "2025-11-30T12:00:00.000Z",
  "expires_at": "2025-11-30T13:00:00.000Z",
  "file_path": "/home/dlvaayuai/storage/med_asst/pdf_store/550e8400-e29b-41d4-a716-446655440000.pdf"
}
```

---

### NormalizedRect

Represents a rectangular region using normalized coordinates (0-1 range).

| Field | Type | Constraints | Description |
|-------|------|-------------|-------------|
| x | float | 0.0 ≤ x ≤ 1.0 | Left edge as fraction of page width |
| y | float | 0.0 ≤ y ≤ 1.0 | Bottom edge as fraction of page height (PDF coords) |
| width | float | 0.0 < width ≤ 1.0 | Width as fraction of page width |
| height | float | 0.0 < height ≤ 1.0 | Height as fraction of page height |

**Validation Rules**:
- `x + width` must be ≤ 1.0
- `y + height` must be ≤ 1.0
- All values must be valid floats (not NaN, not Inf)

**Coordinate System**:
- Origin: Bottom-left of page (PDF standard)
- Y-axis: Increases upward
- All values normalized to 0-1 range (percentage of page dimensions)

---

### OCRRequest

Represents a request to extract text from a PDF region.

| Field | Type | Constraints | Description |
|-------|------|-------------|-------------|
| pdf_id | string | Must exist in storage | Reference to uploaded PDF |
| page | integer | 1 ≤ page ≤ page_count | Target page number (1-indexed) |
| rect | NormalizedRect | Valid coordinates | Region to extract text from |

**Validation Rules**:
- `pdf_id`: Must reference an existing, non-expired document
- `page`: Must be within document's page range
- `rect`: Must pass NormalizedRect validation

---

### OCRResult

Represents the result of text extraction.

| Field | Type | Constraints | Description |
|-------|------|-------------|-------------|
| id | UUID (string) | UUID v4 | Unique identifier for this result |
| text | string | May be empty | Extracted text content |
| image_id | string | Optional | Reference to cropped image (debugging) |

**Notes**:
- `text` may be empty if region contains no recognizable text
- `image_id` is optional, generated for debugging purposes
- Result is transient (not persisted)

---

### SummaryRequest

Represents a request to summarize text content.

| Field | Type | Constraints | Description |
|-------|------|-------------|-------------|
| texts | array[string] | Non-empty array | Array of text strings to summarize |

**Validation Rules**:
- `texts`: Must be a non-empty array
- Empty strings in array are filtered out before processing
- After filtering, at least one non-empty string must remain

---

### SummaryResult

Represents the result of text summarization.

| Field | Type | Constraints | Description |
|-------|------|-------------|-------------|
| summary | string | Non-empty | Generated summary text |
| timestamp | datetime | ISO 8601 UTC | When the summary was generated |
| model_version | string | Non-empty | Identifier of the AI model used |

**Summary Length Guidelines**:
- Input < 500 words: Summary ~20-30% of original
- Input 500-2000 words: Summary ~200-400 words
- Input > 2000 words: Summary ~400-600 words

---

### HealthStatus

Represents system health information.

| Field | Type | Constraints | Description |
|-------|------|-------------|-------------|
| status | string | "healthy" or "degraded" | Overall service status |
| timestamp | datetime | ISO 8601 UTC | When health check was performed |
| version | string | Semver format | API version |
| model_loaded | boolean | - | Whether OCR model is ready |
| gpu_available | boolean | - | Whether GPU is accessible |
| gpu_memory_used | string | Optional | GPU memory usage (e.g., "15.2GB") |
| gpu_memory_total | string | Optional | Total GPU memory (e.g., "49.1GB") |

---

### ErrorResponse

Standardized error response format.

| Field | Type | Constraints | Description |
|-------|------|-------------|-------------|
| error | string | Non-empty | Human-readable error message |

**Error Categories**:
| HTTP Status | Error Type | Example Message |
|-------------|------------|-----------------|
| 400 | Validation Error | "Invalid file type. Only PDF files are accepted." |
| 400 | Validation Error | "File exceeds 10 MB limit" |
| 400 | Validation Error | "Invalid rect format. Expected {x, y, width, height}" |
| 404 | Not Found | "PDF not found" |
| 429 | Rate Limited | "Rate limit exceeded. Try again in 60 seconds." |
| 500 | Server Error | "OCR processing failed. Please try again." |
| 503 | Service Unavailable | "Summarization service temporarily unavailable" |

---

## Relationships

```
PDFDocument (1) ─────────────────── (0..*) OCRRequest
    │                                        │
    │ pdf_id references                      │ produces
    │                                        ▼
    │                               (0..*) OCRResult
    │                                        │
    │                                        │ text used in
    │                                        ▼
    └──────────────────────────── (0..*) SummaryRequest
                                            │
                                            │ produces
                                            ▼
                                    (0..1) SummaryResult
```

## Index Structure

### Filesystem Storage Index

Location: `/home/dlvaayuai/storage/med_asst/pdf_store/index.json`

```json
{
  "documents": {
    "550e8400-e29b-41d4-a716-446655440000": {
      "pdf_id": "550e8400-e29b-41d4-a716-446655440000",
      "filename": "patient_records.pdf",
      "size": 2456789,
      "page_count": 15,
      "uploaded_at": "2025-11-30T12:00:00.000Z",
      "expires_at": "2025-11-30T13:00:00.000Z",
      "file_path": "/home/dlvaayuai/storage/med_asst/pdf_store/550e8400-e29b-41d4-a716-446655440000.pdf"
    }
  },
  "last_cleanup": "2025-11-30T12:05:00.000Z"
}
```

**Index Operations**:
- `add_document`: Insert new entry, write index atomically
- `get_document`: Lookup by pdf_id, check expiration
- `delete_document`: Remove entry and file, update index
- `cleanup_expired`: Remove all documents past expires_at
