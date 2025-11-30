# olmOCR-2 API Documentation

## Overview

This document provides comprehensive specifications for implementing an OCR (Optical Character Recognition) API using the **allenai/olmOCR-2-7B-1025** model. The API is designed to process PDF document snippets (rendered as images) and extract text content with high accuracy, particularly optimized for medical and healthcare documents.

---

## Table of Contents

1. [System Architecture](#system-architecture)
2. [Hardware Requirements](#hardware-requirements)
3. [Software Environment](#software-environment)
4. [Model Specifications](#model-specifications)
5. [API Design](#api-design)
6. [Input/Output Specifications](#inputoutput-specifications)
7. [Code Implementation](#code-implementation)
8. [PDF Processing Pipeline](#pdf-processing-pipeline)
9. [Performance Optimization](#performance-optimization)
10. [Deployment Configuration](#deployment-configuration)
11. [Error Handling](#error-handling)
12. [Testing](#testing)
13. [Security Considerations](#security-considerations)
14. [Troubleshooting](#troubleshooting)

---

## System Architecture

### High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        Client Application                        │
└─────────────────────────────────────────────────────────────────┘
                                 │
                                 ▼
┌─────────────────────────────────────────────────────────────────┐
│                         API Gateway                              │
│              (FastAPI / Flask / Uvicorn)                        │
│                    Port: 8000 (default)                         │
└─────────────────────────────────────────────────────────────────┘
                                 │
                                 ▼
┌─────────────────────────────────────────────────────────────────┐
│                     OCR Processing Layer                         │
│  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐ │
│  │ PDF to Image    │  │ Image           │  │ Model           │ │
│  │ Converter       │──│ Preprocessor    │──│ Inference       │ │
│  │ (pypdfium2)     │  │ (PIL/Pillow)    │  │ (olmOCR-2)      │ │
│  └─────────────────┘  └─────────────────┘  └─────────────────┘ │
└─────────────────────────────────────────────────────────────────┘
                                 │
                                 ▼
┌─────────────────────────────────────────────────────────────────┐
│                      GPU Processing                              │
│           2x NVIDIA RTX A6000 (49GB VRAM each)                  │
│                    CUDA 12.1 / PyTorch 2.5.1                    │
└─────────────────────────────────────────────────────────────────┘
```

### Server Information

| Property | Value |
|----------|-------|
| **Server Location** | Local Server |
| **Platform** | Linux (Ubuntu 22.04) |
| **Kernel** | 6.8.0-86-generic |
| **Python Environment** | `/home/dlvaayuai/olmocr_env/` |
| **Working Directory** | `/home/dlvaayuai/storage/med_asst/` |

---

## Hardware Requirements

### Current Server Configuration

| Component | Specification |
|-----------|---------------|
| **GPU** | 2x NVIDIA RTX A6000 |
| **GPU Memory** | 49,140 MiB (49GB) per GPU |
| **NVIDIA Driver** | 550.67 |
| **CUDA Version** | 12.1 |

### Minimum Requirements

| Component | Minimum | Recommended |
|-----------|---------|-------------|
| **GPU VRAM** | 16GB | 24GB+ |
| **System RAM** | 32GB | 64GB |
| **Storage** | 50GB free | 100GB free |
| **CPU Cores** | 8 | 16+ |

### Memory Usage Estimates

| Operation | GPU Memory | System RAM |
|-----------|------------|------------|
| Model Loading | ~15GB | ~8GB |
| Single Image Inference | ~18GB | ~2GB |
| Batch Processing (4 images) | ~24GB | ~8GB |

---

## Software Environment

### Python Environment Setup

```bash
# Environment location
VENV_PATH="/home/dlvaayuai/olmocr_env"

# Activate environment
source /home/dlvaayuai/olmocr_env/bin/activate

# Python version
Python 3.11.12
```

### Installed Dependencies

```txt
# Core dependencies
torch==2.5.1+cu121
torchvision==0.20.1+cu121
transformers==4.55.2
accelerate==1.12.0

# olmOCR specific
olmocr==0.4.6
compressed-tensors==0.12.2

# Image processing
Pillow==11.3.0
pypdfium2==5.1.0
pypdf==6.4.0

# API framework (to be installed)
fastapi>=0.100.0
uvicorn>=0.23.0
python-multipart>=0.0.6

# Utilities
pydantic>=2.0.0
pyyaml>=6.0
```

### Installation Commands

```bash
# Create and activate virtual environment (if not exists)
/home/dlvaayuai/.local/bin/uv venv /home/dlvaayuai/olmocr_env --python 3.11
source /home/dlvaayuai/olmocr_env/bin/activate

# Install PyTorch with CUDA support
uv pip install torch==2.5.1 torchvision==0.20.1 --index-url https://download.pytorch.org/whl/cu121

# Install olmOCR and dependencies
uv pip install "olmocr>=0.4.0"
uv pip install accelerate compressed-tensors

# Install API dependencies
uv pip install fastapi uvicorn python-multipart pydantic
```

---

## Model Specifications

### Model Details

| Property | Value |
|----------|-------|
| **Model Name** | olmOCR-2-7B-1025 |
| **Model ID** | `allenai/olmOCR-2-7B-1025` |
| **Base Model** | Qwen2.5-VL-7B-Instruct |
| **Parameters** | ~8 Billion |
| **Precision** | bfloat16 |
| **Model Size** | ~15GB |

### Why NOT FP8 Version

The FP8 quantized version (`allenai/olmOCR-2-7B-1025-FP8`) was tested but encountered compatibility issues:

1. **compressed-tensors library conflicts** with current torch version
2. **Model loading hangs** after checkpoint shards are loaded
3. **Decompression overhead** negates memory savings

**Recommendation**: Use the standard bfloat16 version for stability.

### Processor Configuration

```python
# Processor is loaded from base Qwen model
processor = AutoProcessor.from_pretrained("Qwen/Qwen2.5-VL-7B-Instruct")
```

### Model Loading Code

```python
from transformers import AutoProcessor, Qwen2_5_VLForConditionalGeneration
import torch

def load_model():
    """
    Load olmOCR-2 model and processor.

    Returns:
        tuple: (model, processor)
    """
    # Load processor from Qwen base model
    processor = AutoProcessor.from_pretrained(
        "Qwen/Qwen2.5-VL-7B-Instruct"
    )

    # Load olmOCR model
    model = Qwen2_5_VLForConditionalGeneration.from_pretrained(
        "allenai/olmOCR-2-7B-1025",
        torch_dtype=torch.bfloat16,
        device_map="auto",  # Automatically distribute across GPUs
        trust_remote_code=True
    )

    return model, processor
```

### Model Capabilities

- **Document Types**: Medical records, prescriptions, treatment plans, invoices, forms
- **Languages**: Primarily English (multilingual support available)
- **Features**:
  - Text extraction with layout preservation
  - Table detection and extraction
  - Rotation correction
  - Diagram/figure identification
  - Multi-column document handling

### Model Limitations

- Maximum input image size: 1288 pixels (longest dimension)
- Complex handwriting may have reduced accuracy
- Very small text (<8pt) may be missed
- Heavy watermarks can affect accuracy

---

## API Design

### Recommended Framework

**FastAPI** is recommended for the following reasons:
- Async support for better throughput
- Automatic OpenAPI documentation
- Built-in request validation with Pydantic
- Easy file upload handling

### API Endpoints

#### 1. Health Check

```
GET /health
```

**Response:**
```json
{
    "status": "healthy",
    "model_loaded": true,
    "gpu_available": true,
    "gpu_memory_used": "15.2GB",
    "gpu_memory_total": "49.1GB"
}
```

#### 2. OCR - Single Image

```
POST /ocr/image
Content-Type: multipart/form-data
```

**Request:**
- `file`: Image file (PNG, JPEG, TIFF, BMP)
- `output_format`: "text" | "yaml" | "json" (optional, default: "json")

**Response:**
```json
{
    "success": true,
    "metadata": {
        "primary_language": "en",
        "is_rotation_valid": true,
        "rotation_correction": 0,
        "is_table": false,
        "is_diagram": false
    },
    "text": "Extracted text content...",
    "processing_time_ms": 1250
}
```

#### 3. OCR - PDF Document

```
POST /ocr/pdf
Content-Type: multipart/form-data
```

**Request:**
- `file`: PDF file
- `pages`: Page numbers to process (optional, default: all)
- `dpi`: Render DPI (optional, default: 150)
- `output_format`: "text" | "yaml" | "json" (optional, default: "json")

**Response:**
```json
{
    "success": true,
    "total_pages": 3,
    "processed_pages": 3,
    "results": [
        {
            "page": 1,
            "metadata": {...},
            "text": "Page 1 content..."
        },
        {
            "page": 2,
            "metadata": {...},
            "text": "Page 2 content..."
        }
    ],
    "processing_time_ms": 3750
}
```

#### 4. OCR - Base64 Image

```
POST /ocr/base64
Content-Type: application/json
```

**Request:**
```json
{
    "image_base64": "iVBORw0KGgo...",
    "image_format": "png",
    "output_format": "json"
}
```

#### 5. Batch OCR

```
POST /ocr/batch
Content-Type: multipart/form-data
```

**Request:**
- `files`: Multiple image/PDF files
- `output_format`: "text" | "yaml" | "json"

---

## Input/Output Specifications

### Input Requirements

#### Image Specifications

| Property | Requirement |
|----------|-------------|
| **Formats** | PNG, JPEG, TIFF, BMP, WebP |
| **Color Mode** | RGB (converted automatically) |
| **Max Dimension** | 1288 pixels (longest side) |
| **Min Dimension** | 100 pixels recommended |
| **Max File Size** | 20MB recommended |
| **DPI** | 150-300 DPI optimal |

#### PDF Specifications

| Property | Requirement |
|----------|-------------|
| **Format** | PDF 1.4+ |
| **Max Pages** | 100 pages per request |
| **Max File Size** | 50MB recommended |
| **Render DPI** | 150 (default), 72-300 supported |

### Image Preprocessing

```python
from PIL import Image

def preprocess_image(image: Image.Image, max_size: int = 1288) -> Image.Image:
    """
    Preprocess image for olmOCR model.

    Args:
        image: PIL Image object
        max_size: Maximum dimension (default: 1288)

    Returns:
        Preprocessed PIL Image
    """
    # Convert to RGB if necessary
    if image.mode != 'RGB':
        image = image.convert('RGB')

    # Resize if exceeds max dimension
    width, height = image.size
    if max(width, height) > max_size:
        if width > height:
            new_width = max_size
            new_height = int(height * max_size / width)
        else:
            new_height = max_size
            new_width = int(width * max_size / height)
        image = image.resize((new_width, new_height), Image.LANCZOS)

    return image
```

### Output Format

#### YAML Metadata Structure

```yaml
---
primary_language: en          # Detected language code
is_rotation_valid: True       # Whether rotation detection is reliable
rotation_correction: 0        # Degrees rotated (0, 90, 180, 270)
is_table: False              # Contains tabular data
is_diagram: False            # Contains diagrams/figures
---
```

#### JSON Response Structure

```json
{
    "success": true,
    "error": null,
    "metadata": {
        "primary_language": "en",
        "is_rotation_valid": true,
        "rotation_correction": 0,
        "is_table": false,
        "is_diagram": false
    },
    "text": "Extracted text content...",
    "raw_output": "Full model output including YAML header",
    "processing_time_ms": 1250,
    "image_dimensions": {
        "width": 800,
        "height": 1200
    }
}
```

---

## Code Implementation

### Complete API Implementation

```python
#!/usr/bin/env python3
"""
olmOCR-2 API Server
FastAPI-based OCR service using olmOCR-2-7B-1025 model
"""

import io
import base64
import time
import logging
from typing import Optional, List
from contextlib import asynccontextmanager

import torch
from PIL import Image
from fastapi import FastAPI, File, UploadFile, HTTPException, Form
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from transformers import AutoProcessor, Qwen2_5_VLForConditionalGeneration
import pypdfium2 as pdfium

from olmocr.prompts import build_no_anchoring_v4_yaml_prompt

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Global model variables
model = None
processor = None

# ============================================================================
# Pydantic Models
# ============================================================================

class OCRMetadata(BaseModel):
    primary_language: str = "en"
    is_rotation_valid: bool = True
    rotation_correction: int = 0
    is_table: bool = False
    is_diagram: bool = False

class OCRResponse(BaseModel):
    success: bool
    error: Optional[str] = None
    metadata: Optional[OCRMetadata] = None
    text: Optional[str] = None
    raw_output: Optional[str] = None
    processing_time_ms: Optional[float] = None

class Base64Request(BaseModel):
    image_base64: str
    image_format: str = "png"
    output_format: str = "json"

class HealthResponse(BaseModel):
    status: str
    model_loaded: bool
    gpu_available: bool
    gpu_memory_used: Optional[str] = None
    gpu_memory_total: Optional[str] = None

# ============================================================================
# Model Management
# ============================================================================

def load_ocr_model():
    """Load olmOCR model and processor."""
    global model, processor

    logger.info("Loading olmOCR-2 model and processor...")

    # Load processor
    processor = AutoProcessor.from_pretrained("Qwen/Qwen2.5-VL-7B-Instruct")

    # Load model
    model = Qwen2_5_VLForConditionalGeneration.from_pretrained(
        "allenai/olmOCR-2-7B-1025",
        torch_dtype=torch.bfloat16,
        device_map="auto",
        trust_remote_code=True
    )

    logger.info(f"Model loaded on device: {next(model.parameters()).device}")

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    # Startup: Load model
    load_ocr_model()
    yield
    # Shutdown: Cleanup
    global model, processor
    del model
    del processor
    torch.cuda.empty_cache()

# ============================================================================
# FastAPI Application
# ============================================================================

app = FastAPI(
    title="olmOCR-2 API",
    description="OCR API for medical document processing using olmOCR-2-7B-1025",
    version="1.0.0",
    lifespan=lifespan
)

# ============================================================================
# Helper Functions
# ============================================================================

def preprocess_image(image: Image.Image, max_size: int = 1288) -> Image.Image:
    """Preprocess image for model input."""
    if image.mode != 'RGB':
        image = image.convert('RGB')

    width, height = image.size
    if max(width, height) > max_size:
        if width > height:
            new_width = max_size
            new_height = int(height * max_size / width)
        else:
            new_height = max_size
            new_width = int(width * max_size / height)
        image = image.resize((new_width, new_height), Image.LANCZOS)

    return image

def image_to_base64(image: Image.Image) -> str:
    """Convert PIL Image to base64 string."""
    buffered = io.BytesIO()
    image.save(buffered, format="PNG")
    return base64.standard_b64encode(buffered.getvalue()).decode("utf-8")

def parse_ocr_output(output: str) -> tuple[OCRMetadata, str]:
    """Parse model output into metadata and text."""
    metadata = OCRMetadata()
    text = output

    # Parse YAML header if present
    if output.startswith("---"):
        parts = output.split("---", 2)
        if len(parts) >= 3:
            yaml_content = parts[1].strip()
            text = parts[2].strip()

            # Parse YAML fields
            for line in yaml_content.split("\n"):
                if ":" in line:
                    key, value = line.split(":", 1)
                    key = key.strip()
                    value = value.strip()

                    if key == "primary_language":
                        metadata.primary_language = value
                    elif key == "is_rotation_valid":
                        metadata.is_rotation_valid = value.lower() == "true"
                    elif key == "rotation_correction":
                        metadata.rotation_correction = int(value)
                    elif key == "is_table":
                        metadata.is_table = value.lower() == "true"
                    elif key == "is_diagram":
                        metadata.is_diagram = value.lower() == "true"

    return metadata, text

def run_ocr(image: Image.Image) -> tuple[str, float]:
    """
    Run OCR on a single image.

    Args:
        image: PIL Image object

    Returns:
        tuple: (ocr_output, processing_time_ms)
    """
    global model, processor

    start_time = time.time()

    # Preprocess image
    image = preprocess_image(image)

    # Convert to base64
    image_base64 = image_to_base64(image)

    # Build prompt
    prompt = build_no_anchoring_v4_yaml_prompt()

    # Construct message
    messages = [
        {
            "role": "user",
            "content": [
                {"type": "text", "text": prompt},
                {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{image_base64}"}}
            ]
        }
    ]

    # Process inputs
    text = processor.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    inputs = processor(
        text=[text],
        images=[image],
        padding=True,
        return_tensors="pt"
    ).to(model.device)

    # Generate output
    with torch.no_grad():
        output_ids = model.generate(
            **inputs,
            max_new_tokens=2048,
            temperature=0.1,
            do_sample=True
        )

    # Decode output
    generated_ids = output_ids[0][inputs.input_ids.shape[1]:]
    output_text = processor.decode(generated_ids, skip_special_tokens=True)

    processing_time = (time.time() - start_time) * 1000

    return output_text, processing_time

def pdf_to_images(pdf_bytes: bytes, dpi: int = 150) -> List[Image.Image]:
    """Convert PDF to list of PIL Images."""
    images = []
    pdf = pdfium.PdfDocument(pdf_bytes)

    for page_num in range(len(pdf)):
        page = pdf[page_num]
        # Render at specified DPI
        bitmap = page.render(scale=dpi / 72)
        pil_image = bitmap.to_pil()
        images.append(pil_image)

    return images

# ============================================================================
# API Endpoints
# ============================================================================

@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Check API health and model status."""
    gpu_available = torch.cuda.is_available()
    gpu_memory_used = None
    gpu_memory_total = None

    if gpu_available:
        gpu_memory_used = f"{torch.cuda.memory_allocated() / 1024**3:.1f}GB"
        gpu_memory_total = f"{torch.cuda.get_device_properties(0).total_memory / 1024**3:.1f}GB"

    return HealthResponse(
        status="healthy" if model is not None else "loading",
        model_loaded=model is not None,
        gpu_available=gpu_available,
        gpu_memory_used=gpu_memory_used,
        gpu_memory_total=gpu_memory_total
    )

@app.post("/ocr/image", response_model=OCRResponse)
async def ocr_image(
    file: UploadFile = File(...),
    output_format: str = Form("json")
):
    """
    Perform OCR on an uploaded image file.

    Supported formats: PNG, JPEG, TIFF, BMP, WebP
    """
    try:
        # Validate file type
        allowed_types = ["image/png", "image/jpeg", "image/tiff", "image/bmp", "image/webp"]
        if file.content_type not in allowed_types:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported file type: {file.content_type}"
            )

        # Read and process image
        contents = await file.read()
        image = Image.open(io.BytesIO(contents))

        # Run OCR
        raw_output, processing_time = run_ocr(image)

        # Parse output
        metadata, text = parse_ocr_output(raw_output)

        return OCRResponse(
            success=True,
            metadata=metadata,
            text=text,
            raw_output=raw_output,
            processing_time_ms=processing_time
        )

    except Exception as e:
        logger.error(f"OCR error: {str(e)}")
        return OCRResponse(
            success=False,
            error=str(e)
        )

@app.post("/ocr/pdf", response_model=dict)
async def ocr_pdf(
    file: UploadFile = File(...),
    pages: Optional[str] = Form(None),
    dpi: int = Form(150),
    output_format: str = Form("json")
):
    """
    Perform OCR on a PDF document.

    Args:
        file: PDF file
        pages: Comma-separated page numbers (e.g., "1,2,3") or "all"
        dpi: Render DPI (default: 150)
        output_format: Output format (json, text, yaml)
    """
    try:
        if file.content_type != "application/pdf":
            raise HTTPException(
                status_code=400,
                detail="File must be a PDF"
            )

        # Read PDF
        contents = await file.read()
        images = pdf_to_images(contents, dpi=dpi)

        # Determine pages to process
        if pages and pages != "all":
            page_nums = [int(p.strip()) - 1 for p in pages.split(",")]
            images = [images[i] for i in page_nums if 0 <= i < len(images)]

        # Process each page
        results = []
        total_time = 0

        for idx, image in enumerate(images):
            raw_output, processing_time = run_ocr(image)
            metadata, text = parse_ocr_output(raw_output)
            total_time += processing_time

            results.append({
                "page": idx + 1,
                "metadata": metadata.model_dump(),
                "text": text
            })

        return {
            "success": True,
            "total_pages": len(images),
            "processed_pages": len(results),
            "results": results,
            "processing_time_ms": total_time
        }

    except Exception as e:
        logger.error(f"PDF OCR error: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/ocr/base64", response_model=OCRResponse)
async def ocr_base64(request: Base64Request):
    """
    Perform OCR on a base64-encoded image.
    """
    try:
        # Decode base64
        image_bytes = base64.b64decode(request.image_base64)
        image = Image.open(io.BytesIO(image_bytes))

        # Run OCR
        raw_output, processing_time = run_ocr(image)

        # Parse output
        metadata, text = parse_ocr_output(raw_output)

        return OCRResponse(
            success=True,
            metadata=metadata,
            text=text,
            raw_output=raw_output,
            processing_time_ms=processing_time
        )

    except Exception as e:
        logger.error(f"Base64 OCR error: {str(e)}")
        return OCRResponse(
            success=False,
            error=str(e)
        )

# ============================================================================
# Main Entry Point
# ============================================================================

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "api:app",
        host="0.0.0.0",
        port=8000,
        workers=1,  # Single worker due to GPU memory constraints
        reload=False
    )
```

### Save as: `/home/dlvaayuai/storage/med_asst/api.py`

---

## PDF Processing Pipeline

### PDF to Image Conversion

```python
import pypdfium2 as pdfium
from PIL import Image
from typing import List, Optional

def render_pdf_page(
    pdf_path: str,
    page_num: int,
    dpi: int = 150
) -> Image.Image:
    """
    Render a single PDF page to an image.

    Args:
        pdf_path: Path to PDF file
        page_num: Page number (0-indexed)
        dpi: Render resolution (default: 150)

    Returns:
        PIL Image of the rendered page
    """
    pdf = pdfium.PdfDocument(pdf_path)
    page = pdf[page_num]

    # Scale factor: DPI / 72 (PDF default is 72 DPI)
    scale = dpi / 72
    bitmap = page.render(scale=scale)

    return bitmap.to_pil()

def render_pdf_all_pages(
    pdf_bytes: bytes,
    dpi: int = 150,
    max_pages: Optional[int] = None
) -> List[Image.Image]:
    """
    Render all pages of a PDF to images.

    Args:
        pdf_bytes: PDF file contents as bytes
        dpi: Render resolution (default: 150)
        max_pages: Maximum pages to render (None = all)

    Returns:
        List of PIL Images
    """
    pdf = pdfium.PdfDocument(pdf_bytes)
    num_pages = min(len(pdf), max_pages) if max_pages else len(pdf)

    images = []
    for i in range(num_pages):
        page = pdf[i]
        bitmap = page.render(scale=dpi / 72)
        images.append(bitmap.to_pil())

    return images
```

### Optimal DPI Settings

| Document Type | Recommended DPI | Notes |
|---------------|-----------------|-------|
| Standard text documents | 150 | Good balance of quality and speed |
| Small text / fine print | 200-300 | Better for <10pt fonts |
| Forms with checkboxes | 200 | Improves checkbox detection |
| Mixed content | 200 | Tables + text + images |
| Quick preview | 100 | Fast but lower quality |

---

## Performance Optimization

### Model Loading Optimization

```python
# Load model once at startup, not per request
# Use global variables or dependency injection

# For multi-GPU setup
model = Qwen2_5_VLForConditionalGeneration.from_pretrained(
    "allenai/olmOCR-2-7B-1025",
    torch_dtype=torch.bfloat16,
    device_map="auto",  # Distributes across available GPUs
    trust_remote_code=True
)
```

### Inference Optimization

```python
# Use torch.no_grad() to disable gradient computation
with torch.no_grad():
    output_ids = model.generate(
        **inputs,
        max_new_tokens=2048,
        temperature=0.1,
        do_sample=True
    )

# Clear CUDA cache periodically for long-running services
torch.cuda.empty_cache()
```

### Batch Processing (Future Enhancement)

```python
def batch_ocr(images: List[Image.Image], batch_size: int = 4):
    """
    Process multiple images in batches.

    Note: Requires careful memory management.
    """
    results = []
    for i in range(0, len(images), batch_size):
        batch = images[i:i+batch_size]
        # Process batch...
        results.extend(batch_results)
        torch.cuda.empty_cache()
    return results
```

### Performance Benchmarks

| Operation | Time (approx.) |
|-----------|---------------|
| Model loading (first time) | 15-20 minutes (download) |
| Model loading (cached) | 3-5 seconds |
| Single image OCR | 1-3 seconds |
| PDF page (150 DPI) | 1.5-3.5 seconds |
| 10-page PDF | 15-35 seconds |

---

## Deployment Configuration

### Environment Variables

```bash
# Create .env file
cat > /home/dlvaayuai/storage/med_asst/.env << 'EOF'
# Server Configuration
HOST=0.0.0.0
PORT=8000
WORKERS=1

# Model Configuration
MODEL_ID=allenai/olmOCR-2-7B-1025
PROCESSOR_ID=Qwen/Qwen2.5-VL-7B-Instruct
MODEL_DTYPE=bfloat16

# Processing Configuration
MAX_IMAGE_SIZE=1288
DEFAULT_PDF_DPI=150
MAX_TOKENS=2048

# Logging
LOG_LEVEL=INFO

# CUDA Configuration
CUDA_VISIBLE_DEVICES=0,1
EOF
```

### Systemd Service Configuration

```ini
# /etc/systemd/system/olmocr-api.service
[Unit]
Description=olmOCR-2 API Service
After=network.target

[Service]
Type=simple
User=dlvaayuai
WorkingDirectory=/home/dlvaayuai/storage/med_asst
Environment="PATH=/home/dlvaayuai/olmocr_env/bin"
ExecStart=/home/dlvaayuai/olmocr_env/bin/python -m uvicorn api:app --host 0.0.0.0 --port 8000
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

### Start Commands

```bash
# Development mode
source /home/dlvaayuai/olmocr_env/bin/activate
cd /home/dlvaayuai/storage/med_asst
uvicorn api:app --host 0.0.0.0 --port 8000 --reload

# Production mode
uvicorn api:app --host 0.0.0.0 --port 8000 --workers 1

# With systemd
sudo systemctl start olmocr-api
sudo systemctl enable olmocr-api
sudo systemctl status olmocr-api
```

### Docker Configuration (Optional)

```dockerfile
# Dockerfile
FROM nvidia/cuda:12.1.0-runtime-ubuntu22.04

# Install Python
RUN apt-get update && apt-get install -y python3.11 python3-pip

# Set working directory
WORKDIR /app

# Copy requirements
COPY requirements.txt .
RUN pip install -r requirements.txt

# Copy application
COPY . .

# Expose port
EXPOSE 8000

# Run application
CMD ["uvicorn", "api:app", "--host", "0.0.0.0", "--port", "8000"]
```

---

## Error Handling

### Common Errors and Solutions

| Error | Cause | Solution |
|-------|-------|----------|
| `CUDA out of memory` | GPU memory exhausted | Reduce batch size, clear cache |
| `Model loading timeout` | Slow network/disk | Ensure model is cached locally |
| `Invalid image format` | Unsupported file type | Convert to PNG/JPEG first |
| `PDF rendering failed` | Corrupted PDF | Validate PDF before processing |
| `Token limit exceeded` | Document too long | Split into smaller sections |

### Error Response Format

```json
{
    "success": false,
    "error": "Detailed error message",
    "error_code": "CUDA_OOM",
    "suggestions": [
        "Try reducing image size",
        "Clear GPU cache and retry"
    ]
}
```

---

## Testing

### Test Images Location

```
/home/dlvaayuai/storage/images/
├── Medication.png      # Medical prescription document
├── Treatmentplan.png   # Treatment plan document
└── Treatmentplan_ocr.txt  # Expected OCR output
```

### Test Script

```python
#!/usr/bin/env python3
"""Test script for olmOCR API"""

import requests
import base64

API_URL = "http://localhost:8000"

def test_health():
    """Test health endpoint"""
    response = requests.get(f"{API_URL}/health")
    print("Health:", response.json())

def test_image_ocr():
    """Test image OCR endpoint"""
    with open("/home/dlvaayuai/storage/images/Medication.png", "rb") as f:
        files = {"file": f}
        response = requests.post(f"{API_URL}/ocr/image", files=files)
    print("Image OCR:", response.json())

def test_base64_ocr():
    """Test base64 OCR endpoint"""
    with open("/home/dlvaayuai/storage/images/Treatmentplan.png", "rb") as f:
        image_base64 = base64.b64encode(f.read()).decode()

    response = requests.post(
        f"{API_URL}/ocr/base64",
        json={"image_base64": image_base64, "image_format": "png"}
    )
    print("Base64 OCR:", response.json())

if __name__ == "__main__":
    test_health()
    test_image_ocr()
    test_base64_ocr()
```

### Expected Test Output

For `Medication.png`:
```
Current Outpatient Medications:
• acetaminophen (TYLENOL) 325 MG tablet...
• CALCIUM-VITAMIN D PO...
• diazepam (VALIUM) 10 MG tablet...
[Additional medications...]
```

For `Treatmentplan.png`:
```
PLAN
This patient will be seen 2 times per week for 8 weeks.
Treatment to include:
Gait Training...
Manual Therapy...
[Additional treatments...]
```

---

## Security Considerations

### Input Validation

```python
# File size limits
MAX_FILE_SIZE = 50 * 1024 * 1024  # 50MB

# Allowed file types
ALLOWED_IMAGE_TYPES = ["image/png", "image/jpeg", "image/tiff", "image/bmp"]
ALLOWED_PDF_TYPE = "application/pdf"

# Validate file before processing
def validate_upload(file: UploadFile):
    if file.size > MAX_FILE_SIZE:
        raise HTTPException(status_code=413, detail="File too large")
    if file.content_type not in ALLOWED_IMAGE_TYPES + [ALLOWED_PDF_TYPE]:
        raise HTTPException(status_code=400, detail="Invalid file type")
```

### API Security

- Implement rate limiting (e.g., 100 requests/minute)
- Use API keys for authentication
- Enable HTTPS in production
- Sanitize file names to prevent path traversal
- Log all requests for audit purposes

### Data Privacy

- Do not store uploaded documents permanently
- Clear temporary files after processing
- Consider HIPAA compliance for medical documents
- Implement data encryption at rest and in transit

---

## Troubleshooting

### Debug Commands

```bash
# Check GPU status
nvidia-smi

# Check CUDA availability
python -c "import torch; print(torch.cuda.is_available())"

# Check model cache
ls -la ~/.cache/huggingface/hub/

# Test model loading
python -c "
from transformers import AutoProcessor, Qwen2_5_VLForConditionalGeneration
import torch
model = Qwen2_5_VLForConditionalGeneration.from_pretrained(
    'allenai/olmOCR-2-7B-1025',
    torch_dtype=torch.bfloat16,
    device_map='auto'
)
print('Model loaded successfully')
"

# Check API logs
journalctl -u olmocr-api -f
```

### Common Issues

1. **Model not loading**
   - Check disk space: `df -h`
   - Verify cache permissions: `ls -la ~/.cache/huggingface/`

2. **Slow inference**
   - Check GPU utilization: `nvidia-smi`
   - Ensure CUDA is being used: `torch.cuda.is_available()`

3. **Memory issues**
   - Monitor GPU memory: `watch -n 1 nvidia-smi`
   - Restart service to clear memory leaks

---

## Appendix

### Model Cache Location

```
~/.cache/huggingface/hub/
├── models--allenai--olmOCR-2-7B-1025/
│   └── snapshots/
│       └── [hash]/
│           ├── config.json
│           ├── model-00001-of-00004.safetensors
│           ├── model-00002-of-00004.safetensors
│           ├── model-00003-of-00004.safetensors
│           └── model-00004-of-00004.safetensors
└── models--Qwen--Qwen2.5-VL-7B-Instruct/
    └── snapshots/
        └── [hash]/
            └── [processor files]
```

### Quick Reference Commands

```bash
# Activate environment
source /home/dlvaayuai/olmocr_env/bin/activate

# Start API server
cd /home/dlvaayuai/storage/med_asst && uvicorn api:app --host 0.0.0.0 --port 8000

# Run single OCR test
python /home/dlvaayuai/olmocr_test/test_olmocr.py

# Check GPU memory
nvidia-smi --query-gpu=memory.used,memory.total --format=csv

# Clear HuggingFace cache (if needed)
rm -rf ~/.cache/huggingface/hub/models--allenai--olmOCR-2-7B-1025/
```

---

## Version History

| Version | Date | Changes |
|---------|------|---------|
| 1.0.0 | 2024-11-30 | Initial documentation |

---

## Contact & Support

For issues or enhancements related to this OCR API implementation, refer to:

- **olmOCR Repository**: https://github.com/allenai/olmocr
- **Model Card**: https://huggingface.co/allenai/olmOCR-2-7B-1025
- **Transformers Documentation**: https://huggingface.co/docs/transformers

---

*Document generated for medical document OCR API development*
