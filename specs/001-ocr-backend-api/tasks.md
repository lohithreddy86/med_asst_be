# Tasks: Medical Document OCR Backend API

**Input**: Design documents from `/specs/001-ocr-backend-api/`
**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/openapi.yaml, quickstart.md

**Organization**: Tasks are grouped by user story to enable independent implementation and testing of each story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2, US3)
- Include exact file paths in descriptions

## Path Conventions

- **Single project**: `src/`, `tests/` at repository root (as defined in plan.md)

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Project initialization and basic structure

- [x] T001 Create project directory structure per plan.md (src/, tests/, src/models/, src/services/, src/api/routes/, src/api/middleware/, src/utils/)
- [x] T002 Create requirements.txt with dependencies: fastapi, uvicorn, python-multipart, pypdfium2, Pillow, transformers, torch, accelerate, pydantic, slowapi, aiofiles, httpx
- [x] T003 [P] Create .env.example with all configuration variables from quickstart.md
- [x] T004 [P] Create src/__init__.py and all package __init__.py files
- [x] T005 [P] Create src/config.py with Pydantic BaseSettings for environment configuration

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Core infrastructure that MUST be complete before ANY user story can be implemented

**CRITICAL**: No user story work can begin until this phase is complete

- [ ] T006 Create src/models/__init__.py with shared Pydantic base models and error response model (ErrorResponse)
- [ ] T007 [P] Create src/api/errors.py with HTTPException handlers and standardized error format {"error": "<message>"}
- [ ] T008 [P] Create src/api/middleware/logging.py with structured JSON logging (no PHI - exclude file content, extracted text)
- [ ] T009 [P] Create src/api/middleware/rate_limit.py using slowapi (upload: 10/min, OCR: 60/min, summarize: 10/min)
- [ ] T010 [P] Create src/api/middleware/cors.py with configurable CORS origins
- [ ] T011 Create src/utils/coordinates.py with normalized_to_pixels() coordinate conversion function per research.md
- [ ] T012 [P] Create src/utils/validators.py with PDF security validation (JavaScript, external URLs, launch actions)
- [ ] T013 Create src/main.py with FastAPI application skeleton, lifespan context manager, middleware registration
- [ ] T014 Create tests/conftest.py with pytest fixtures for test client, mock storage, mock OCR model
- [ ] T015 [P] Create tests/unit/test_coordinates.py with coordinate conversion unit tests (Constitution VI compliance)
- [ ] T016 [P] Create tests/unit/test_validators.py with PDF validation unit tests (Constitution VI compliance)

**Checkpoint**: Foundation ready - user story implementation can now begin

---

## Phase 3: User Story 1 - Upload Medical PDF Document (Priority: P1) MVP

**Goal**: Medical associates can upload PDF documents and receive a unique identifier for subsequent operations

**Independent Test**: Upload a valid PDF via POST /api/upload-pdf and verify response contains pdf_id, filename, size, page_count

### Implementation for User Story 1

- [ ] T017 [P] [US1] Create src/models/pdf_document.py with PDFDocument model (pdf_id, filename, size, page_count, uploaded_at, expires_at, file_path)
- [ ] T018 [US1] Create src/services/storage.py with StorageService class (add_document, get_document, delete_document, cleanup_expired)
- [ ] T019 [US1] Implement JSON index file operations in storage.py (atomic writes, index rebuild on corruption per NFR-008)
- [ ] T020 [US1] Create src/services/pdf_processor.py with PDF validation (MIME type, size ≤10MB, page count extraction, password-protected check per FR-007a)
- [ ] T021 [US1] Implement PDF security scan in pdf_processor.py (JavaScript, external URLs, launch actions per FR-006)
- [ ] T022 [US1] Create src/api/routes/upload.py with POST /api/upload-pdf endpoint implementing FR-001 through FR-007a
- [ ] T023 [US1] Add TTL cleanup background task to storage.py (runs every 60 seconds per FR-024, 5-minute tolerance per FR-024a)
- [ ] T024 [US1] Register upload route in src/main.py and apply rate limit (10/min per FR-027)

**Checkpoint**: User Story 1 complete - PDF upload with validation, storage, and TTL cleanup working

---

## Phase 4: User Story 2 - Extract Text from PDF Region (Priority: P2)

**Goal**: Medical associates can extract text from a rectangular region of an uploaded PDF page using OCR

**Independent Test**: After uploading a PDF, POST /api/snip-crop with pdf_id, page, and rect coordinates; verify response contains extracted text

**Dependencies**: Requires User Story 1 (PDF must be uploaded first)

### Implementation for User Story 2

- [ ] T025 [P] [US2] Create src/models/ocr.py with NormalizedRect, SnipRequest, SnipResponse models per data-model.md
- [ ] T026 [US2] Create src/services/ocr_service.py with OCRService class skeleton and model loading in __init__
- [ ] T027 [US2] Implement model loading using transformers in ocr_service.py (Qwen2.5-VL-7B-Instruct processor, olmOCR-2-7B-1025 model per research.md)
- [ ] T028 [US2] Implement PDF page rendering in pdf_processor.py using pypdfium2 at 300 DPI per FR-012
- [ ] T029 [US2] Implement coordinate conversion in ocr_service.py using utils/coordinates.py (PDF bottom-left to image top-left per FR-013)
- [ ] T030 [US2] Implement image cropping and OCR inference in ocr_service.py with olmocr prompts
- [ ] T031 [US2] Create src/api/routes/ocr.py with POST /api/snip-crop endpoint implementing FR-008 through FR-015
- [ ] T032 [US2] Add request validation in ocr.py (page range per FR-009, coordinates 0-1 per FR-010, bounds check per FR-011)
- [ ] T033 [US2] Register OCR route in src/main.py, apply rate limit (60/min), integrate model loading in lifespan
- [ ] T034 [US2] Implement degraded mode handling (503 if model not loaded per NFR-007)

**Checkpoint**: User Story 2 complete - OCR text extraction from PDF regions working

---

## Phase 5: User Story 3 - Summarize Extracted Texts (Priority: P3)

**Goal**: Medical associates can generate AI-powered summaries of extracted text focusing on key medical information

**Independent Test**: POST /api/summarize with texts array; verify response contains summary, timestamp, model_version

**Dependencies**: Standalone (texts can come from any source, not just OCR)

### Implementation for User Story 3

- [ ] T035 [P] [US3] Create src/models/summary.py with SummarizeRequest, SummarizeResponse models per data-model.md
- [ ] T036 [US3] Create src/services/summarizer.py with SummarizerService class
- [ ] T037 [US3] Implement Ollama connectivity check in summarizer.py (503 if unavailable per FR-020a)
- [ ] T038 [US3] Implement adaptive summary length logic in summarizer.py based on input word count per FR-019
- [ ] T039 [US3] Implement medical-focused system prompt in summarizer.py (diagnoses, medications, dosages, vital signs, lab results, treatment plans, allergies, patient history per FR-018)
- [ ] T040 [US3] Create src/api/routes/summarize.py with POST /api/summarize endpoint implementing FR-016 through FR-020a
- [ ] T041 [US3] Add input validation in summarize.py (non-empty array, filter empty strings per FR-017, max 50,000 chars per FR-016a)
- [ ] T042 [US3] Register summarize route in src/main.py, apply rate limit (10/min)

**Checkpoint**: User Story 3 complete - AI summarization of medical texts working

---

## Phase 6: User Story 4 - System Health Monitoring (Priority: P4)

**Goal**: Operations staff can verify API service status including OCR model and Ollama availability

**Independent Test**: GET /api/health returns status, model_loaded, gpu_available, and Ollama connectivity status

**Dependencies**: Requires OCR service and Summarizer service to be available for status checks

### Implementation for User Story 4

- [ ] T043 [P] [US4] Create src/models/health.py with HealthResponse model (status, timestamp, version, model_loaded, gpu_available, ollama_available)
- [ ] T044 [US4] Create src/api/routes/health.py with GET /api/health endpoint implementing FR-021, FR-021a
- [ ] T045 [US4] Implement GPU memory reporting in health.py (gpu_memory_used, gpu_memory_total)
- [ ] T046 [US4] Register health route in src/main.py (no rate limit needed per spec)

**Checkpoint**: User Story 4 complete - Health monitoring endpoint working

---

## Phase 7: User Story 5 - Document Lifecycle Management (Priority: P5)

**Goal**: Medical associates can check document existence and delete documents before automatic TTL expiration

**Independent Test**: Upload PDF, GET /api/pdf/{id} returns metadata, DELETE /api/pdf/{id} removes document, subsequent GET returns 404

**Dependencies**: Requires User Story 1 (storage service)

### Implementation for User Story 5

- [ ] T047 [P] [US5] Create src/models/pdf_info.py with PdfInfoResponse model per data-model.md
- [ ] T048 [US5] Create src/api/routes/pdf.py with GET /api/pdf/{pdfId} endpoint implementing FR-022
- [ ] T049 [US5] Add DELETE /api/pdf/{pdfId} endpoint to pdf.py implementing FR-023
- [ ] T050 [US5] Register PDF routes in src/main.py

**Checkpoint**: User Story 5 complete - Document info and deletion endpoints working

---

## Phase 8: Polish & Cross-Cutting Concerns

**Purpose**: Improvements that affect multiple user stories

- [ ] T051 [P] Add Retry-After header to rate limit responses in rate_limit.py per FR-027a
- [ ] T052 [P] Verify all error responses follow FR-025a status code mapping (400, 404, 429, 500, 503)
- [ ] T053 [P] Add storage failure handling (503 with "Storage service temporarily unavailable" per FR-030)
- [ ] T054 Validate CORS configuration works with configured origins per FR-026
- [ ] T055 [P] Create tests/unit/test_storage.py with storage service unit tests
- [ ] T056 Create tests/integration/test_workflow.py with upload → OCR → summarize flow test
- [ ] T057 Create tests/contract/test_api_contracts.py validating OpenAPI schema compliance
- [ ] T058 Run quickstart.md validation (all curl examples should work)
- [ ] T059 Final security review: verify no PHI in logs, TTL cleanup working, rate limits enforced

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies - can start immediately
- **Foundational (Phase 2)**: Depends on Setup completion - BLOCKS all user stories
- **User Stories (Phases 3-7)**: All depend on Foundational phase completion
  - US1 (Upload): Can start after Phase 2
  - US2 (OCR): Requires US1 completion (needs PDF storage)
  - US3 (Summarize): Can start after Phase 2 (standalone)
  - US4 (Health): Requires US2 and US3 (reports their status)
  - US5 (Lifecycle): Requires US1 completion (needs PDF storage)
- **Polish (Phase 8)**: Depends on all user stories being complete

### User Story Independence

| Story | Can Start After | Depends On |
|-------|-----------------|------------|
| US1 (Upload) | Phase 2 | None |
| US2 (OCR) | US1 | Storage service, PDF processor |
| US3 (Summarize) | Phase 2 | None (standalone) |
| US4 (Health) | US2, US3 | OCR service, Summarizer service |
| US5 (Lifecycle) | US1 | Storage service |

### Parallel Opportunities

**Within Phase 1 (Setup)**:
- T003, T004, T005 can run in parallel

**Within Phase 2 (Foundational)**:
- T007, T008, T009, T010, T012, T015, T016 can run in parallel

**After Foundational**:
- US1 and US3 can run in parallel (different services, no dependencies)
- Once US1 complete: US2 and US5 can run in parallel
- US4 must wait for US2 and US3

---

## Parallel Example: Foundational Phase

```bash
# Launch all foundational middleware and tests in parallel:
Task: "Create src/api/errors.py with HTTPException handlers"
Task: "Create src/api/middleware/logging.py with structured JSON logging"
Task: "Create src/api/middleware/rate_limit.py using slowapi"
Task: "Create src/api/middleware/cors.py with configurable CORS origins"
Task: "Create src/utils/validators.py with PDF security validation"
Task: "Create tests/unit/test_coordinates.py with coordinate conversion unit tests"
Task: "Create tests/unit/test_validators.py with PDF validation unit tests"
```

## Parallel Example: User Stories 1 and 3

```bash
# After Phase 2, launch US1 and US3 in parallel (different services):
# US1 tasks: T017-T024 (Upload)
# US3 tasks: T035-T042 (Summarize)
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1: Setup
2. Complete Phase 2: Foundational (CRITICAL - blocks all stories)
3. Complete Phase 3: User Story 1 (PDF Upload)
4. **STOP and VALIDATE**: Test upload endpoint independently
5. Deploy/demo with upload capability only

### Incremental Delivery

1. Setup + Foundational → Foundation ready
2. Add User Story 1 (Upload) → Test independently → Deploy (MVP!)
3. Add User Story 2 (OCR) → Test independently → Deploy (Core value!)
4. Add User Story 3 (Summarize) → Test independently → Deploy
5. Add User Story 4 (Health) → Test independently → Deploy
6. Add User Story 5 (Lifecycle) → Test independently → Deploy
7. Complete Polish phase → Final release

### Recommended MVP Scope

**MVP**: User Story 1 (Upload) + User Story 2 (OCR)
- This delivers the core value proposition: upload PDFs and extract text
- Summarization (US3) and Health (US4) can be added incrementally

---

## Notes

- [P] tasks = different files, no dependencies
- [Story] label maps task to specific user story for traceability
- Each user story should be independently completable and testable
- Commit after each task or logical group
- Stop at any checkpoint to validate story independently
- Storage service is the critical dependency for US1, US2, US5
- OCR model loads at startup via lifespan manager (may take 3-5 seconds)
- All logging must exclude PHI per FR-028, FR-028a
