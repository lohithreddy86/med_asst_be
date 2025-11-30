# Quickstart: Medical Document OCR Backend API

**Date**: 2025-11-30
**Branch**: `001-ocr-backend-api`

## Prerequisites

### System Requirements

- **OS**: Ubuntu 22.04 (or compatible Linux)
- **Python**: 3.11+
- **GPU**: NVIDIA GPU with 16GB+ VRAM (RTX A6000 recommended)
- **CUDA**: 12.1
- **RAM**: 32GB minimum
- **Storage**: 50GB free space

### System Dependencies

```bash
# Ubuntu/Debian
sudo apt-get update
sudo apt-get install -y poppler-utils tesseract-ocr tesseract-ocr-eng
```

### Python Environment

```bash
# Using existing olmocr environment
source /home/dlvaayuai/olmocr_env/bin/activate

# Or create new environment
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### Ollama Setup

Ensure Ollama is running with the gpt-oss 120b model:

```bash
# Start Ollama service (if not running)
ollama serve

# Pull the model (if not already available)
ollama pull gpt-oss:120b

# Verify model is available
ollama list
```

## Installation

### 1. Clone and Setup

```bash
cd /home/dlvaayuai/storage/med_asst/med_asst_be

# Install dependencies
pip install -r requirements.txt
```

### 2. Create Storage Directory

```bash
mkdir -p /home/dlvaayuai/storage/med_asst/pdf_store
```

### 3. Configure Environment

Create `.env` file in project root:

```bash
# Server Configuration
HOST=0.0.0.0
PORT=8000

# Storage Configuration
PDF_STORE_PATH=/home/dlvaayuai/storage/med_asst/pdf_store
PDF_TTL_SECONDS=3600

# OCR Configuration
OCR_DPI=300
OCR_MODEL_ID=allenai/olmOCR-2-7B-1025
OCR_PROCESSOR_ID=Qwen/Qwen2.5-VL-7B-Instruct

# Summarization Configuration
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=gpt-oss:120b

# CORS Configuration
CORS_ORIGINS=http://localhost:3000

# Rate Limiting
RATE_LIMIT_UPLOAD=10/minute
RATE_LIMIT_OCR=60/minute
RATE_LIMIT_SUMMARIZE=10/minute

# Logging
LOG_LEVEL=INFO
```

## Running the Server

### Development Mode

```bash
# From project root
uvicorn src.main:app --reload --host 0.0.0.0 --port 8000
```

### Production Mode

```bash
uvicorn src.main:app --host 0.0.0.0 --port 8000 --workers 1
```

**Note**: Use single worker due to GPU memory constraints. The OCR model requires ~15-18GB VRAM.

## API Usage Examples

### Health Check

```bash
curl http://localhost:8000/api/health
```

Expected response:
```json
{
  "status": "healthy",
  "timestamp": "2025-11-30T12:00:00.000Z",
  "version": "1.0.0",
  "model_loaded": true,
  "gpu_available": true
}
```

### Upload PDF

```bash
curl -X POST http://localhost:8000/api/upload-pdf \
  -F "file=@/path/to/document.pdf"
```

Expected response:
```json
{
  "pdf_id": "550e8400-e29b-41d4-a716-446655440000",
  "filename": "document.pdf",
  "size": 2456789,
  "page_count": 15,
  "message": "PDF uploaded successfully"
}
```

### Extract Text (OCR)

```bash
curl -X POST http://localhost:8000/api/snip-crop \
  -H "Content-Type: application/json" \
  -d '{
    "pdf_id": "550e8400-e29b-41d4-a716-446655440000",
    "page": 1,
    "rect": {
      "x": 0.1,
      "y": 0.5,
      "width": 0.8,
      "height": 0.2
    }
  }'
```

Expected response:
```json
{
  "id": "123e4567-e89b-12d3-a456-426614174000",
  "text": "Patient Name: John Doe\nDate of Birth: 01/15/1980",
  "image_id": "img_abc123"
}
```

### Summarize Texts

```bash
curl -X POST http://localhost:8000/api/summarize \
  -H "Content-Type: application/json" \
  -d '{
    "texts": [
      "Patient Name: John Doe\nDate of Birth: 01/15/1980",
      "Diagnosis: Type 2 Diabetes\nMedications: Metformin 500mg"
    ]
  }'
```

Expected response:
```json
{
  "summary": "Patient John Doe (DOB: 01/15/1980) has been diagnosed with Type 2 Diabetes and is currently on Metformin 500mg.",
  "timestamp": "2025-11-30T12:00:00.000Z",
  "model_version": "gpt-oss-120b"
}
```

### Get PDF Info

```bash
curl http://localhost:8000/api/pdf/550e8400-e29b-41d4-a716-446655440000
```

### Delete PDF

```bash
curl -X DELETE http://localhost:8000/api/pdf/550e8400-e29b-41d4-a716-446655440000
```

## Running Tests

### All Tests

```bash
pytest tests/ -v
```

### Unit Tests Only

```bash
pytest tests/unit/ -v
```

### Integration Tests

```bash
pytest tests/integration/ -v
```

### Contract Tests

```bash
pytest tests/contract/ -v
```

### With Coverage

```bash
pytest tests/ --cov=src --cov-report=html
```

## Troubleshooting

### Model Not Loading

```bash
# Check GPU availability
nvidia-smi

# Check CUDA
python -c "import torch; print(torch.cuda.is_available())"

# Check model cache
ls -la ~/.cache/huggingface/hub/models--allenai--olmOCR-2-7B-1025/
```

### Ollama Connection Issues

```bash
# Check if Ollama is running
curl http://localhost:11434/api/tags

# Restart Ollama
systemctl restart ollama
# or
ollama serve
```

### Storage Permission Issues

```bash
# Ensure storage directory exists and is writable
ls -la /home/dlvaayuai/storage/med_asst/pdf_store
chmod 755 /home/dlvaayuai/storage/med_asst/pdf_store
```

### Rate Limit Exceeded

If you receive 429 errors, wait for the rate limit window to reset:
- Upload: 10 requests per minute
- OCR: 60 requests per minute
- Summarize: 10 requests per minute

## API Documentation

Once the server is running, access interactive API documentation at:

- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc
- **OpenAPI JSON**: http://localhost:8000/openapi.json

## Next Steps

1. Run the server and verify health endpoint
2. Test upload with a sample PDF
3. Test OCR extraction on a region
4. Test summarization with extracted text
5. Verify TTL cleanup is working (documents removed after 1 hour)
