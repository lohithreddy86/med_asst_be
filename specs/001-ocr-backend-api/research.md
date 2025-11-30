# Research: Medical Document OCR Backend API

**Date**: 2025-11-30
**Branch**: `001-ocr-backend-api`
**Sources**: `Notes/backend_readme.md`, `Notes/ocr_readme.md`

## Technology Decisions

### 1. OCR Engine Selection

**Decision**: olmOCR-2-7B-1025 model via transformers library

**Rationale**:
- Pre-validated on local server with 2x NVIDIA RTX A6000 GPUs (49GB VRAM each)
- Model already cached at `~/.cache/huggingface/hub/models--allenai--olmOCR-2-7B-1025/`
- Optimized for medical document processing with table/diagram detection
- Includes rotation correction for scanned documents
- bfloat16 precision provides good balance of speed and accuracy

**Alternatives Considered**:
- FP8 quantized version: Rejected due to compressed-tensors library conflicts
- Tesseract: Retained as fallback but lower accuracy on complex layouts
- Cloud OCR (Google Vision, AWS Textract): Rejected due to PHI concerns and latency

**Implementation Notes**:
- Load processor from `Qwen/Qwen2.5-VL-7B-Instruct` base model
- Use `device_map="auto"` for multi-GPU distribution
- Load model at startup via FastAPI lifespan context manager
- Maximum input image size: 1288 pixels (longest dimension)

### 2. PDF Processing Library

**Decision**: pypdfium2 as primary, pdf2image as fallback

**Rationale**:
- pypdfium2 provides fast rendering with native Python bindings
- Supports rendering at variable DPI (300 DPI for OCR accuracy)
- Lower memory footprint than pdf2image for large documents
- pdf2image provides compatibility fallback if pypdfium2 fails

**Alternatives Considered**:
- PyMuPDF (fitz): Good performance but licensing concerns for commercial use
- pdf2image only: Higher overhead due to Poppler subprocess calls
- PyPDF2: Text extraction only, no image rendering

**Implementation Notes**:
- Render at 300 DPI for OCR accuracy (configurable via environment)
- Scale factor: `dpi / 72` for pypdfium2 render() method
- Convert rendered bitmap to PIL Image for OCR pipeline

### 3. Storage Backend

**Decision**: Local filesystem at `/home/dlvaayuai/storage/med_asst/pdf_store`

**Rationale**:
- Simplest implementation for MVP
- Direct file access for maximum I/O performance
- Metadata stored in JSON index file for TTL tracking
- Easy to migrate to Redis/S3 later via storage service abstraction

**Alternatives Considered**:
- In-memory dict: Data loss on restart, memory constraints
- Redis: Excellent TTL support but adds deployment complexity
- S3/MinIO: Best for distributed deployments, overkill for MVP

**Implementation Notes**:
- Directory structure: `{pdf_store}/{uuid}.pdf` for files
- Metadata index: `{pdf_store}/index.json` with TTL timestamps
- Background task for TTL cleanup (check every 60 seconds)
- Atomic writes using temp file + rename pattern

### 4. Summarization Service

**Decision**: Ollama with gpt-oss 120b model (local deployment)

**Rationale**:
- Local deployment keeps PHI within network boundary
- No API keys or external service dependencies
- gpt-oss 120b has strong medical text comprehension
- Ollama provides simple HTTP API compatible with OpenAI client pattern

**Alternatives Considered**:
- OpenAI GPT-4: Excellent quality but external API (PHI concerns)
- Claude API: Strong medical understanding but external API
- Local LLaMA: Lower quality for medical summarization

**Implementation Notes**:
- Ollama endpoint: `http://localhost:11434/api/generate`
- Model: `gpt-oss:120b` (verify exact model name)
- System prompt focuses on medical content extraction
- Adaptive summary length based on input word count

### 5. Rate Limiting Approach

**Decision**: slowapi library with in-memory backend

**Rationale**:
- Built specifically for FastAPI/Starlette
- Simple configuration with decorator syntax
- In-memory storage sufficient for single-server MVP
- Easy migration to Redis backend for scaling

**Alternatives Considered**:
- Custom middleware: More control but reinventing the wheel
- nginx rate limiting: Requires additional infrastructure
- Redis-based: Overkill for single-server deployment

**Implementation Notes**:
- Limits per IP address (configurable)
- Upload: 10/minute, OCR: 60/minute, Summarize: 10/minute
- Return 429 Too Many Requests with Retry-After header

### 6. Coordinate Conversion Algorithm

**Decision**: Implement coordinate conversion utility as per backend_readme.md specification

**Rationale**:
- Frontend uses PDF coordinate system (origin bottom-left, Y increases upward)
- Image processing uses screen coordinates (origin top-left, Y increases downward)
- Normalized coordinates (0-1) ensure resolution independence

**Implementation Notes**:
```python
def normalized_to_pixels(rect: dict, page_width: int, page_height: int) -> dict:
    left = int(rect['x'] * page_width)
    right = int((rect['x'] + rect['width']) * page_width)
    bottom = int((1.0 - rect['y']) * page_height)
    top = int((1.0 - rect['y'] - rect['height']) * page_height)
    return {'left': left, 'top': top, 'right': right, 'bottom': bottom}
```

### 7. PDF Security Validation

**Decision**: Custom validator checking for JavaScript, external URLs, and launch actions

**Rationale**:
- Medical PDFs should not contain executable content
- Prevent potential security exploits via crafted PDFs
- Constitution requires input sanitization

**Alternatives Considered**:
- pypdf JavaScript detection: Limited detection capabilities
- External PDF sanitizer: Adds deployment complexity
- No validation: Violates constitution security principle

**Implementation Notes**:
- Parse PDF structure for `/JS`, `/JavaScript`, `/Launch`, `/URI` keys
- Reject with 400 error if unsafe content detected
- Log security rejections (without file content)

## Integration Patterns

### OCR Service Integration

```
Request Flow:
1. API receives snip-crop request with pdf_id, page, rect
2. Storage service retrieves PDF bytes by pdf_id
3. PDF processor renders page to image at 300 DPI
4. Coordinate converter transforms normalized rect to pixel coords
5. Image cropped to specified region
6. OCR service runs inference on cropped image
7. Response returned with extracted text and timing
```

### Summarization Service Integration

```
Request Flow:
1. API receives summarize request with texts array
2. Filter empty strings from array
3. Calculate target summary length based on input word count
4. Build system prompt for medical summarization
5. Call Ollama API with combined text
6. Parse response and return summary with metadata
```

## Performance Optimizations

### Model Loading

- Use FastAPI lifespan context manager for startup/shutdown
- Load model once, keep in global state
- Pre-warm model with dummy inference during startup

### File I/O

- Use async file operations where possible (aiofiles)
- Stream large uploads to disk instead of memory buffering
- Use memory-mapped files for PDF reading when beneficial

### Response Caching

- Not implemented for MVP (PHI concerns with caching)
- Future: Consider short-lived cache for repeated OCR on same region

## Security Considerations

### PHI Protection

- No extracted text in logs (use placeholder like `[TEXT_EXTRACTED]`)
- No file contents in error messages
- TTL-based automatic cleanup prevents data accumulation
- Rate limiting prevents abuse/scraping

### Input Validation

- PDF MIME type validation before processing
- File size limit enforced (10MB)
- Coordinate bounds checking (0-1 range, within page)
- Page number bounds checking (1 to page_count)

### Error Handling

- Generic error messages in production
- Detailed errors only in development mode
- Log errors without sensitive context

## Open Questions (Resolved)

| Question | Resolution |
|----------|------------|
| Storage backend for MVP | Local filesystem at `/home/dlvaayuai/storage/med_asst/pdf_store` |
| Summarization provider | Ollama with gpt-oss 120b model |
| Failover strategy | No automatic failover; immediate error on failure |
| Authentication model | Frontend handles auth; backend uses CSRF tokens |
