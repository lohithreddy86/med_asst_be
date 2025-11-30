# Medical Document OCR API - Frontend Integration Guide

## Table of Contents

1. [Overview](#overview)
2. [Server Network Configuration](#server-network-configuration)
   - [Backend Server Details](#backend-server-details)
   - [Network Access Scenarios](#network-access-scenarios)
3. [Base Configuration](#base-configuration)
   - [Environment-Based API URL](#environment-based-api-url-configuration)
   - [React/Next.js Setup](#reactnextjs-environment-variables)
   - [Vite Setup](#vite-environment-variables)
4. [Authentication & CORS](#authentication--cors)
   - [Configure Frontend Origin](#important-configure-frontend-origin-on-backend)
   - [Verify CORS Configuration](#verify-cors-configuration)
5. [Network Troubleshooting](#network-troubleshooting)
6. [Rate Limiting](#rate-limiting)
7. [API Endpoints](#api-endpoints)
   - [Health Check](#1-health-check)
   - [Upload PDF](#2-upload-pdf)
   - [OCR Text Extraction](#3-ocr-text-extraction-snip-crop)
   - [Summarization](#4-summarization)
   - [Get PDF Info](#5-get-pdf-info)
   - [Delete PDF](#6-delete-pdf)
8. [Error Handling](#error-handling)
9. [Data Models (TypeScript)](#data-models-typescript)
10. [Workflow Examples](#workflow-examples)
11. [Best Practices](#best-practices)
12. [React Integration Examples](#react-integration-examples)

---

## Quick Start - Connect Your Frontend

### Step 1: Configure API URL in Your Frontend

```typescript
// In your frontend code (React/Next.js/Vite)
const API_BASE_URL = 'http://192.168.1.190:8000';
```

Or via environment variable:
```bash
# .env.local (Next.js) or .env (Vite)
NEXT_PUBLIC_API_URL=http://192.168.1.190:8000
# or
VITE_API_URL=http://192.168.1.190:8000
```

### Step 2: Configure CORS on Backend Server

SSH into the server and create/edit `.env`:

```bash
# On server: /home/dlvaayuai/storage/med_asst/med_asst_be/.env
CORS_ORIGINS=http://localhost:3000,http://localhost:5173,http://<YOUR-LAPTOP-IP>:3000
```

Then restart the server:
```bash
pkill -f "uvicorn src.main:app"
PYTHONPATH=/home/dlvaayuai/storage/med_asst/med_asst_be \
  /home/dlvaayuai/olmocr_env/bin/python -m uvicorn src.main:app \
  --host 0.0.0.0 --port 8000 &
```

### Step 3: Test Connection

```typescript
// In browser console or your app
fetch('http://192.168.1.190:8000/api/health')
  .then(r => r.json())
  .then(console.log);
// Should show: { status: "healthy", model_loaded: true, ... }
```

---

## Overview

The Medical Document OCR API provides endpoints for:
- **PDF Upload**: Upload medical documents for processing
- **OCR (Snip & Crop)**: Extract text from specific regions of PDF pages
- **Summarization**: Generate AI-powered summaries of extracted text
- **Document Lifecycle**: Retrieve and delete uploaded documents

### Key Features
- GPU-accelerated OCR using olmOCR-2-7B model
- Medical-focused AI summarization via Ollama
- Automatic document expiration (1 hour TTL by default)
- Rate limiting per endpoint
- Comprehensive error handling

---

## Server Network Configuration

### Backend Server Details

| Property | Value |
|----------|-------|
| **Hostname** | `vaayuputhra` |
| **Local IP** | `192.168.1.190` |
| **Public IP** | `49.205.217.16` |
| **API Port** | `8000` |
| **Protocol** | HTTP (HTTPS recommended for production) |

### Network Access Scenarios

#### Scenario 1: Same Local Network (Office/Home WiFi)

If the user's laptop is on the **same network** as the server:

```typescript
// Use local IP address
const API_BASE_URL = 'http://192.168.1.190:8000';
```

**Requirements:**
- Both devices on same WiFi/LAN network
- No firewall blocking port 8000
- Server binding to `0.0.0.0` (already configured)

#### Scenario 2: Internet Access (Different Networks)

If users access from **outside the local network** (home, coffee shop, etc.):

```typescript
// Use public IP (requires port forwarding)
const API_BASE_URL = 'http://49.205.217.16:8000';

// Or use domain name (recommended)
const API_BASE_URL = 'https://api.yourdomain.com';
```

**Requirements:**
- Router port forwarding: External port 8000 → Internal 192.168.1.190:8000
- Firewall allowing inbound connections on port 8000
- Consider using a domain name with DNS pointing to public IP
- **HTTPS strongly recommended** for internet access

#### Scenario 3: VPN Access (Secure Remote Access)

For secure access without exposing the server to the internet:

```typescript
// Use local IP through VPN tunnel
const API_BASE_URL = 'http://192.168.1.190:8000';
```

**Requirements:**
- VPN server running on the network (WireGuard, OpenVPN, etc.)
- Users connect to VPN before accessing the API
- More secure than direct internet exposure

---

## Base Configuration

### Environment-Based API URL Configuration

Create a configuration that adapts to different environments:

```typescript
// config/api.ts

type Environment = 'development' | 'staging' | 'production';

const API_URLS: Record<Environment, string> = {
  // Local development (frontend and backend on same machine)
  development: 'http://localhost:8000',

  // Same network access (office/LAN)
  staging: 'http://192.168.1.190:8000',

  // Production (internet access with domain)
  production: 'https://api.yourdomain.com',
};

// Determine environment
function getEnvironment(): Environment {
  // Option 1: Use environment variable
  if (process.env.NEXT_PUBLIC_API_ENV) {
    return process.env.NEXT_PUBLIC_API_ENV as Environment;
  }

  // Option 2: Auto-detect based on hostname
  const hostname = typeof window !== 'undefined' ? window.location.hostname : '';

  if (hostname === 'localhost' || hostname === '127.0.0.1') {
    return 'development';
  }

  if (hostname.includes('staging') || hostname.match(/192\.168\./)) {
    return 'staging';
  }

  return 'production';
}

export const API_BASE_URL = API_URLS[getEnvironment()];

// Or use environment variable directly (recommended for flexibility)
export const API_BASE_URL_ENV = process.env.NEXT_PUBLIC_API_URL || 'http://192.168.1.190:8000';
```

### React/Next.js Environment Variables

Create `.env.local` file in your frontend project:

```bash
# .env.local (for local development)
NEXT_PUBLIC_API_URL=http://localhost:8000

# .env.staging (for same-network testing)
NEXT_PUBLIC_API_URL=http://192.168.1.190:8000

# .env.production (for internet deployment)
NEXT_PUBLIC_API_URL=https://api.yourdomain.com
```

Usage in code:

```typescript
const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL!;
```

### Vite Environment Variables

For Vite-based projects (React, Vue, etc.):

```bash
# .env
VITE_API_URL=http://192.168.1.190:8000
```

```typescript
const API_BASE_URL = import.meta.env.VITE_API_URL;
```

### Default Headers

```typescript
const defaultHeaders = {
  'Content-Type': 'application/json',
};

// For file uploads, do NOT set Content-Type (browser will set multipart/form-data)
```

---

## Authentication & CORS

### CORS Configuration

The API implements CORS with configurable allowed origins.

**Current Configuration:**
- **Default Allowed Origin**: `http://localhost:3000`
- **Allowed Methods**: `GET`, `POST`, `DELETE`, `OPTIONS`
- **Allowed Headers**: `Content-Type`, `X-CSRF-Token`
- **Credentials**: Allowed (`allow_credentials: true`)

### IMPORTANT: Configure Frontend Origin on Backend

**Before your frontend can connect**, you must add your frontend's origin to the backend CORS configuration.

#### Step 1: Determine Your Frontend Origin

Your frontend origin depends on how you're running it:

| Scenario | Frontend Origin |
|----------|-----------------|
| Local dev (npm run dev) | `http://localhost:3000` or `http://localhost:5173` |
| Same network (by IP) | `http://<your-laptop-ip>:3000` |
| Deployed (domain) | `https://yourapp.com` |

#### Step 2: Update Backend CORS Configuration

**Option A: Environment Variable (Recommended)**

Create or edit `.env` file on the backend server:

```bash
# /home/dlvaayuai/storage/med_asst/med_asst_be/.env

# Single origin
CORS_ORIGINS=http://localhost:3000

# Multiple origins (comma-separated) - ADD YOUR FRONTEND HERE
CORS_ORIGINS=http://localhost:3000,http://localhost:5173,http://192.168.1.100:3000,https://yourapp.com
```

Then restart the API server for changes to take effect.

**Option B: Edit config.py directly**

Edit `/home/dlvaayuai/storage/med_asst/med_asst_be/src/config.py`:

```python
cors_origins: str = Field(
    default="http://localhost:3000,http://192.168.1.100:3000",  # Add your origins
    description="Comma-separated list of allowed CORS origins"
)
```

#### Step 3: Restart the Backend Server

```bash
# Kill existing server and restart
pkill -f "uvicorn src.main:app"

# Start with olmocr environment
PYTHONPATH=/home/dlvaayuai/storage/med_asst/med_asst_be \
  /home/dlvaayuai/olmocr_env/bin/python -m uvicorn src.main:app \
  --host 0.0.0.0 --port 8000
```

### Verify CORS Configuration

Test from your frontend's browser console:

```javascript
// This should NOT throw a CORS error
fetch('http://192.168.1.190:8000/api/health')
  .then(r => r.json())
  .then(console.log)
  .catch(console.error);
```

If you see a CORS error like:
```
Access to fetch at 'http://192.168.1.190:8000/api/health' from origin 'http://localhost:3000'
has been blocked by CORS policy
```

Then your frontend origin is not in the CORS_ORIGINS list.

### Example Fetch Configuration

```typescript
// For JSON requests
const response = await fetch(`${API_BASE_URL}/api/endpoint`, {
  method: 'POST',
  credentials: 'include', // Include cookies if needed
  headers: {
    'Content-Type': 'application/json',
  },
  body: JSON.stringify(data),
});

// For file uploads
const response = await fetch(`${API_BASE_URL}/api/upload-pdf`, {
  method: 'POST',
  credentials: 'include',
  // NO Content-Type header for FormData - browser sets it automatically
  body: formData,
});
```

---

## Network Troubleshooting

### Common Issues and Solutions

#### Issue 1: "Connection Refused"

```
TypeError: Failed to fetch
```

**Causes & Solutions:**
1. **Server not running** → Start the backend server
2. **Wrong IP/port** → Verify API_BASE_URL matches server
3. **Firewall blocking** → Allow port 8000 in firewall

```bash
# Check if server is running
curl http://192.168.1.190:8000/api/health

# If on the server itself
curl http://localhost:8000/api/health
```

#### Issue 2: "CORS Error"

```
Access to fetch has been blocked by CORS policy
```

**Solution:** Add your frontend origin to CORS_ORIGINS (see above)

#### Issue 3: "Network Timeout" (from external network)

**Causes:**
1. Public IP not accessible (ISP blocking or dynamic IP)
2. Port forwarding not configured on router
3. Server firewall blocking external connections

**Solutions:**
- Configure port forwarding on your router
- Use a VPN solution instead
- Consider a cloud deployment (AWS, GCP, etc.)

#### Issue 4: "SSL/HTTPS Required"

Some browsers block mixed content (HTTPS page loading HTTP API).

**Solutions:**
1. **Development**: Use HTTP for both frontend and API
2. **Production**: Set up HTTPS with Let's Encrypt:

```bash
# Install certbot and configure nginx as reverse proxy
sudo apt install certbot python3-certbot-nginx
sudo certbot --nginx -d api.yourdomain.com
```

### Connectivity Check Script

Save and run this on the user's laptop to verify connectivity:

```typescript
// connectivity-check.ts
async function checkAPIConnectivity(baseUrl: string): Promise<void> {
  console.log(`Testing connectivity to: ${baseUrl}`);

  try {
    const response = await fetch(`${baseUrl}/api/health`, {
      method: 'GET',
      signal: AbortSignal.timeout(10000), // 10 second timeout
    });

    if (response.ok) {
      const health = await response.json();
      console.log('✅ Connection successful!');
      console.log('Server status:', health.status);
      console.log('OCR model loaded:', health.model_loaded);
      console.log('Ollama available:', health.ollama_available);
    } else {
      console.log('❌ Server returned error:', response.status);
    }
  } catch (error) {
    if (error instanceof TypeError) {
      console.log('❌ Connection failed - server unreachable or CORS error');
      console.log('   Check: Is the server running? Is CORS configured?');
    } else if (error.name === 'TimeoutError') {
      console.log('❌ Connection timed out');
      console.log('   Check: Network connectivity, firewall rules');
    } else {
      console.log('❌ Error:', error.message);
    }
  }
}

// Test with your server
checkAPIConnectivity('http://192.168.1.190:8000');
```

---

## Rate Limiting

Rate limits are enforced per client IP address.

| Endpoint | Rate Limit | Notes |
|----------|------------|-------|
| `/api/upload-pdf` | 10/minute | File upload |
| `/api/snip-crop` | 60/minute | OCR processing |
| `/api/summarize` | 10/minute | AI summarization |
| `/api/health` | No limit | Health checks |
| `/api/pdf/{id}` | No limit | Document info |
| `/api/pdf/{id}` (DELETE) | No limit | Document deletion |

### Rate Limit Response

When rate limit is exceeded:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 60
Content-Type: application/json

{
  "error": "Rate limit exceeded. Please try again later."
}
```

### Handling Rate Limits in Frontend

```typescript
async function fetchWithRateLimitRetry(
  url: string,
  options: RequestInit,
  maxRetries = 3
): Promise<Response> {
  for (let i = 0; i < maxRetries; i++) {
    const response = await fetch(url, options);

    if (response.status === 429) {
      const retryAfter = parseInt(response.headers.get('Retry-After') || '60');
      console.log(`Rate limited. Retrying in ${retryAfter}s...`);
      await new Promise(resolve => setTimeout(resolve, retryAfter * 1000));
      continue;
    }

    return response;
  }

  throw new Error('Max retries exceeded due to rate limiting');
}
```

---

## API Endpoints

### 1. Health Check

Check the status of all backend services.

```http
GET /api/health
```

#### Response (200 OK)

```typescript
interface HealthResponse {
  status: 'healthy' | 'degraded';
  timestamp: string;      // ISO 8601 format
  version: string;        // API version (e.g., "1.0.0")
  model_loaded: boolean;  // OCR model ready
  gpu_available: boolean; // GPU accessible
  ollama_available: boolean; // Summarization service ready
  gpu_memory_used: string | null;  // e.g., "7.1GB"
  gpu_memory_total: string | null; // e.g., "47.5GB"
}
```

#### Example Response

```json
{
  "status": "healthy",
  "timestamp": "2025-11-30T17:05:21.584347+00:00",
  "version": "1.0.0",
  "model_loaded": true,
  "gpu_available": true,
  "ollama_available": true,
  "gpu_memory_used": "7.1GB",
  "gpu_memory_total": "47.5GB"
}
```

#### Status Values

| Status | Meaning |
|--------|---------|
| `healthy` | All services operational, OCR model loaded |
| `degraded` | OCR model not loaded or services unavailable |

#### Frontend Implementation

```typescript
async function checkHealth(): Promise<HealthResponse> {
  const response = await fetch(`${API_BASE_URL}/api/health`);
  return response.json();
}

// Use to show service status indicator
const health = await checkHealth();
if (!health.model_loaded) {
  showWarning('OCR service is not available');
}
if (!health.ollama_available) {
  showWarning('Summarization service is not available');
}
```

---

### 2. Upload PDF

Upload a PDF document for processing.

```http
POST /api/upload-pdf
Content-Type: multipart/form-data
```

#### Request

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `file` | File | Yes | PDF file (max 10MB) |

#### Validation Rules

- **File Type**: Must be `application/pdf`
- **Max Size**: 10MB (10,485,760 bytes)
- **Security**: No password-protected PDFs
- **Security**: No JavaScript in PDF (blocks malicious PDFs)

#### Response (200 OK)

```typescript
interface UploadResponse {
  pdf_id: string;    // UUID v4 for subsequent operations
  filename: string;  // Original filename (sanitized)
  size: number;      // File size in bytes
  page_count: number; // Number of pages
}
```

#### Example Response

```json
{
  "pdf_id": "d8298f34-ada2-4cc6-a583-52ba12b5d827",
  "filename": "medical_report.pdf",
  "size": 246526,
  "page_count": 3
}
```

#### Error Responses

| Status | Condition | Example Error |
|--------|-----------|---------------|
| 400 | Invalid file type | `"Only PDF files are allowed"` |
| 400 | File too large | `"File size exceeds maximum of 10MB"` |
| 400 | Password protected | `"Password-protected PDFs are not supported"` |
| 400 | Contains JavaScript | `"PDF contains JavaScript and was rejected for security reasons"` |
| 429 | Rate limited | `"Rate limit exceeded. Please try again later."` |
| 503 | Storage unavailable | `"Storage service temporarily unavailable"` |

#### Frontend Implementation

```typescript
async function uploadPDF(file: File): Promise<UploadResponse> {
  // Validate file type before upload
  if (file.type !== 'application/pdf') {
    throw new Error('Please select a PDF file');
  }

  // Validate file size (10MB)
  if (file.size > 10 * 1024 * 1024) {
    throw new Error('File size must be less than 10MB');
  }

  const formData = new FormData();
  formData.append('file', file);

  const response = await fetch(`${API_BASE_URL}/api/upload-pdf`, {
    method: 'POST',
    credentials: 'include',
    body: formData,
  });

  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.error || 'Upload failed');
  }

  return response.json();
}

// Usage with file input
const fileInput = document.querySelector<HTMLInputElement>('#pdf-input');
fileInput?.addEventListener('change', async (e) => {
  const file = (e.target as HTMLInputElement).files?.[0];
  if (file) {
    try {
      const result = await uploadPDF(file);
      console.log('Uploaded:', result.pdf_id);
    } catch (error) {
      console.error('Upload error:', error);
    }
  }
});
```

---

### 3. OCR Text Extraction (Snip & Crop)

Extract text from a rectangular region of a PDF page.

```http
POST /api/snip-crop
Content-Type: application/json
```

#### Request Body

```typescript
interface SnipRequest {
  pdf_id: string;    // From upload response
  page: number;      // Page number (1-indexed)
  rect: {
    x: number;       // Left edge (0-1, fraction of page width)
    y: number;       // Bottom edge (0-1, PDF coordinates, origin bottom-left)
    width: number;   // Width (0-1, fraction of page width)
    height: number;  // Height (0-1, fraction of page height)
  };
}
```

#### Coordinate System

**IMPORTANT**: The API uses PDF coordinate system:
- **Origin**: Bottom-left corner of page
- **Y-axis**: Increases upward (opposite of screen coordinates)
- **Values**: Normalized 0-1 (fraction of page dimensions)

```
         1.0 ┌─────────────────┐
             │                 │
             │    Selection    │
         y   │    ┌─────┐      │
         ↑   │    │     │      │
             │    └─────┘      │
             │                 │
         0.0 └─────────────────┘
             0.0      x →     1.0
```

#### Converting Screen Coordinates to PDF Coordinates

```typescript
interface ScreenRect {
  x: number;      // Left position in pixels
  y: number;      // Top position in pixels (screen coords, origin top-left)
  width: number;  // Width in pixels
  height: number; // Height in pixels
}

interface PDFRect {
  x: number;      // Left edge (0-1)
  y: number;      // Bottom edge (0-1, PDF coords)
  width: number;  // Width (0-1)
  height: number; // Height (0-1)
}

function screenToPDFCoords(
  screenRect: ScreenRect,
  pageWidth: number,   // Displayed page width in pixels
  pageHeight: number   // Displayed page height in pixels
): PDFRect {
  // Normalize to 0-1 range
  const x = screenRect.x / pageWidth;
  const width = screenRect.width / pageWidth;
  const height = screenRect.height / pageHeight;

  // Convert Y from screen (top-left origin) to PDF (bottom-left origin)
  // Screen: y=0 is top, y increases downward
  // PDF: y=0 is bottom, y increases upward
  const screenBottom = screenRect.y + screenRect.height;
  const y = 1 - (screenBottom / pageHeight);

  return { x, y, width, height };
}

// Example: User selects region at screen coordinates (100, 50) with size (200, 100)
// Page displayed at 800x1000 pixels
const pdfRect = screenToPDFCoords(
  { x: 100, y: 50, width: 200, height: 100 },
  800,  // pageWidth
  1000  // pageHeight
);
// Result: { x: 0.125, y: 0.85, width: 0.25, height: 0.1 }
```

#### Response (200 OK)

```typescript
interface SnipResponse {
  id: string;           // Unique result ID (UUID v4)
  text: string;         // Extracted text (may be empty)
  image_id: string | null; // Reserved for future use
}
```

#### Example Request

```json
{
  "pdf_id": "d8298f34-ada2-4cc6-a583-52ba12b5d827",
  "page": 1,
  "rect": {
    "x": 0.0,
    "y": 0.0,
    "width": 1.0,
    "height": 1.0
  }
}
```

#### Example Response

```json
{
  "id": "b6563487-8e56-499a-a084-ec9d48e9125d",
  "text": "PLAN\n\nThis patient will be seen 2 times per week for 8 weeks.\n\nTreatment to include:\nGait Training to improve mechanics...",
  "image_id": null
}
```

#### Error Responses

| Status | Condition | Example Error |
|--------|-----------|---------------|
| 400 | Invalid page number | `"Invalid page number: 5. Document has 3 pages."` |
| 400 | Invalid coordinates | `"Invalid rect: x + width exceeds 1"` |
| 400 | Invalid coordinates | `"Invalid rect: y + height exceeds 1"` |
| 404 | PDF not found | `"PDF not found"` |
| 429 | Rate limited | `"Rate limit exceeded. Please try again later."` |
| 503 | OCR unavailable | `"OCR service unavailable. Model not loaded."` |
| 503 | OCR failed | `"OCR processing failed. Please try again."` |

#### Frontend Implementation

```typescript
async function extractText(
  pdfId: string,
  page: number,
  rect: PDFRect
): Promise<SnipResponse> {
  // Validate coordinates
  if (rect.x < 0 || rect.x > 1 || rect.y < 0 || rect.y > 1) {
    throw new Error('Coordinates must be between 0 and 1');
  }
  if (rect.x + rect.width > 1 || rect.y + rect.height > 1) {
    throw new Error('Selection extends beyond page bounds');
  }
  if (rect.width <= 0 || rect.height <= 0) {
    throw new Error('Selection must have positive dimensions');
  }

  const response = await fetch(`${API_BASE_URL}/api/snip-crop`, {
    method: 'POST',
    credentials: 'include',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      pdf_id: pdfId,
      page,
      rect,
    }),
  });

  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.error || 'OCR failed');
  }

  return response.json();
}
```

#### Performance Notes

- OCR processing takes **6-12 seconds** per request
- Show a loading indicator during processing
- Consider debouncing selection changes
- Full-page OCR (`rect: {x:0, y:0, width:1, height:1}`) is slower than region OCR

---

### 4. Summarization

Generate an AI-powered summary of text content.

```http
POST /api/summarize
Content-Type: application/json
```

#### Request Body

```typescript
interface SummarizeRequest {
  texts: string[];  // Array of text strings to summarize
}
```

#### Validation Rules

- `texts` array must not be empty
- `texts` must contain at least one non-empty string
- Total character count must not exceed 50,000

#### Response (200 OK)

```typescript
interface SummarizeResponse {
  summary: string;       // Generated summary
  timestamp: string;     // ISO 8601 format
  model_version: string; // AI model identifier (e.g., "gpt-oss:120b")
}
```

#### Example Request

```json
{
  "texts": [
    "This patient will be seen 2 times per week for 8 weeks.",
    "Treatment to include: Gait Training, Manual Therapy, Neuromuscular re-education."
  ]
}
```

#### Example Response

```json
{
  "summary": "Patient to receive physical therapy twice weekly for eight weeks. Plan includes gait training, manual therapy, and neuromuscular re-education.",
  "timestamp": "2025-11-30T17:07:58.548615+00:00",
  "model_version": "gpt-oss:120b"
}
```

#### Error Responses

| Status | Condition | Example Error |
|--------|-----------|---------------|
| 400 | Empty texts array | `"Invalid body.texts: texts array must contain at least one non-empty string"` |
| 400 | Text too long | `"Input text exceeds maximum length of 50,000 characters"` |
| 429 | Rate limited | `"Rate limit exceeded. Please try again later."` |
| 503 | Service unavailable | `"Summarization service temporarily unavailable"` |

#### Frontend Implementation

```typescript
async function summarizeTexts(texts: string[]): Promise<SummarizeResponse> {
  // Filter and validate
  const filteredTexts = texts.filter(t => t.trim().length > 0);
  if (filteredTexts.length === 0) {
    throw new Error('Please provide at least one non-empty text');
  }

  const totalLength = filteredTexts.reduce((sum, t) => sum + t.length, 0);
  if (totalLength > 50000) {
    throw new Error('Total text length exceeds 50,000 characters');
  }

  const response = await fetch(`${API_BASE_URL}/api/summarize`, {
    method: 'POST',
    credentials: 'include',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ texts: filteredTexts }),
  });

  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.error || 'Summarization failed');
  }

  return response.json();
}
```

#### Performance Notes

- Summarization takes **5-20 seconds** depending on input length
- Longer texts produce proportionally longer processing times
- Show progress indicator during processing

---

### 5. Get PDF Info

Retrieve metadata for an uploaded PDF.

```http
GET /api/pdf/{pdf_id}
```

#### Path Parameters

| Parameter | Type | Description |
|-----------|------|-------------|
| `pdf_id` | string | Document identifier from upload |

#### Response (200 OK)

```typescript
interface PdfInfoResponse {
  pdf_id: string;
  filename: string;
  size: number;        // Bytes
  page_count: number;
  uploaded_at: string; // ISO 8601
  expires_at: string;  // ISO 8601
}
```

#### Example Response

```json
{
  "pdf_id": "d8298f34-ada2-4cc6-a583-52ba12b5d827",
  "filename": "medical_report.pdf",
  "size": 246526,
  "page_count": 3,
  "uploaded_at": "2025-11-30T17:05:56.616289+00:00",
  "expires_at": "2025-11-30T18:05:56.616289+00:00"
}
```

#### Error Responses

| Status | Condition | Example Error |
|--------|-----------|---------------|
| 404 | PDF not found | `"PDF not found"` |
| 503 | Storage unavailable | `"Storage service temporarily unavailable"` |

#### Frontend Implementation

```typescript
async function getPdfInfo(pdfId: string): Promise<PdfInfoResponse> {
  const response = await fetch(`${API_BASE_URL}/api/pdf/${pdfId}`, {
    credentials: 'include',
  });

  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.error || 'Failed to get PDF info');
  }

  return response.json();
}

// Check if document will expire soon
const info = await getPdfInfo(pdfId);
const expiresAt = new Date(info.expires_at);
const remainingMs = expiresAt.getTime() - Date.now();
if (remainingMs < 5 * 60 * 1000) { // Less than 5 minutes
  showWarning('Document will expire soon. Please complete your work.');
}
```

---

### 6. Delete PDF

Delete an uploaded PDF document.

```http
DELETE /api/pdf/{pdf_id}
```

#### Path Parameters

| Parameter | Type | Description |
|-----------|------|-------------|
| `pdf_id` | string | Document identifier from upload |

#### Response (200 OK)

```json
{
  "message": "Document deleted successfully"
}
```

#### Error Responses

| Status | Condition | Example Error |
|--------|-----------|---------------|
| 404 | PDF not found | `"PDF not found"` |
| 503 | Storage unavailable | `"Storage service temporarily unavailable"` |

#### Frontend Implementation

```typescript
async function deletePdf(pdfId: string): Promise<void> {
  const response = await fetch(`${API_BASE_URL}/api/pdf/${pdfId}`, {
    method: 'DELETE',
    credentials: 'include',
  });

  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.error || 'Failed to delete PDF');
  }
}
```

---

## Error Handling

### Standard Error Format

All error responses follow this format:

```typescript
interface ErrorResponse {
  error: string;  // Human-readable error message
}
```

### HTTP Status Codes

| Code | Meaning | When Used |
|------|---------|-----------|
| 200 | Success | Request completed successfully |
| 400 | Bad Request | Validation error, invalid input |
| 404 | Not Found | Document not found |
| 429 | Too Many Requests | Rate limit exceeded |
| 500 | Internal Server Error | Unexpected server error |
| 503 | Service Unavailable | Service temporarily unavailable |

### Global Error Handler

```typescript
class APIError extends Error {
  constructor(
    message: string,
    public status: number,
    public retryable: boolean
  ) {
    super(message);
    this.name = 'APIError';
  }
}

async function handleResponse<T>(response: Response): Promise<T> {
  if (response.ok) {
    return response.json();
  }

  const error = await response.json().catch(() => ({ error: 'Unknown error' }));
  const message = error.error || 'Request failed';

  // Determine if error is retryable
  const retryable = [429, 503].includes(response.status);

  throw new APIError(message, response.status, retryable);
}

// Usage
try {
  const result = await handleResponse<UploadResponse>(response);
} catch (error) {
  if (error instanceof APIError) {
    if (error.status === 429) {
      showToast('Please wait before trying again');
    } else if (error.status === 503) {
      showToast('Service temporarily unavailable');
    } else {
      showToast(error.message);
    }
  }
}
```

---

## Data Models (TypeScript)

Complete TypeScript definitions for all API models:

```typescript
// ==================== Request Models ====================

interface UploadRequest {
  file: File;  // PDF file via FormData
}

interface SnipRequest {
  pdf_id: string;
  page: number;
  rect: NormalizedRect;
}

interface NormalizedRect {
  x: number;      // 0-1, left edge
  y: number;      // 0-1, bottom edge (PDF coords)
  width: number;  // 0-1, > 0
  height: number; // 0-1, > 0
}

interface SummarizeRequest {
  texts: string[];
}

// ==================== Response Models ====================

interface UploadResponse {
  pdf_id: string;
  filename: string;
  size: number;
  page_count: number;
}

interface SnipResponse {
  id: string;
  text: string;
  image_id: string | null;
}

interface SummarizeResponse {
  summary: string;
  timestamp: string;
  model_version: string;
}

interface PdfInfoResponse {
  pdf_id: string;
  filename: string;
  size: number;
  page_count: number;
  uploaded_at: string;
  expires_at: string;
}

interface HealthResponse {
  status: 'healthy' | 'degraded';
  timestamp: string;
  version: string;
  model_loaded: boolean;
  gpu_available: boolean;
  ollama_available: boolean;
  gpu_memory_used: string | null;
  gpu_memory_total: string | null;
}

interface ErrorResponse {
  error: string;
}

interface DeleteResponse {
  message: string;
}
```

---

## Workflow Examples

### Complete Upload → OCR → Summarize Workflow

```typescript
async function processDocument(file: File): Promise<{
  pdfId: string;
  text: string;
  summary: string;
}> {
  // Step 1: Check service health
  const health = await checkHealth();
  if (!health.model_loaded) {
    throw new Error('OCR service is not available. Please try again later.');
  }
  if (!health.ollama_available) {
    throw new Error('Summarization service is not available.');
  }

  // Step 2: Upload PDF
  console.log('Uploading PDF...');
  const uploadResult = await uploadPDF(file);
  console.log(`Uploaded: ${uploadResult.filename} (${uploadResult.page_count} pages)`);

  // Step 3: Extract text from all pages
  console.log('Extracting text...');
  const extractedTexts: string[] = [];

  for (let page = 1; page <= uploadResult.page_count; page++) {
    const ocrResult = await extractText(uploadResult.pdf_id, page, {
      x: 0, y: 0, width: 1, height: 1, // Full page
    });
    if (ocrResult.text.trim()) {
      extractedTexts.push(ocrResult.text);
    }
  }

  if (extractedTexts.length === 0) {
    throw new Error('No text could be extracted from the document');
  }

  // Step 4: Summarize extracted text
  console.log('Generating summary...');
  const summaryResult = await summarizeTexts(extractedTexts);

  // Step 5: Return results (optionally delete PDF)
  return {
    pdfId: uploadResult.pdf_id,
    text: extractedTexts.join('\n\n'),
    summary: summaryResult.summary,
  };
}

// Usage
try {
  const result = await processDocument(selectedFile);
  console.log('Summary:', result.summary);
} catch (error) {
  console.error('Processing failed:', error.message);
}
```

### Region Selection OCR Workflow

```typescript
interface SelectionState {
  pdfId: string;
  pageNumber: number;
  pageWidth: number;
  pageHeight: number;
}

async function handleRegionSelection(
  state: SelectionState,
  screenRect: ScreenRect
): Promise<string> {
  // Convert screen coordinates to PDF coordinates
  const pdfRect = screenToPDFCoords(
    screenRect,
    state.pageWidth,
    state.pageHeight
  );

  // Validate selection size (minimum 1% of page)
  if (pdfRect.width < 0.01 || pdfRect.height < 0.01) {
    throw new Error('Selection too small. Please select a larger region.');
  }

  // Extract text from region
  const result = await extractText(state.pdfId, state.pageNumber, pdfRect);

  return result.text;
}
```

---

## Best Practices

### 1. Always Check Health First

```typescript
async function ensureServicesReady(): Promise<void> {
  const health = await checkHealth();

  if (health.status === 'degraded') {
    const issues: string[] = [];
    if (!health.model_loaded) issues.push('OCR');
    if (!health.ollama_available) issues.push('Summarization');

    throw new Error(`Services unavailable: ${issues.join(', ')}`);
  }
}
```

### 2. Handle Document Expiration

Documents automatically expire after 1 hour (default). Track expiration and warn users:

```typescript
function useDocumentExpiration(pdfId: string) {
  const [expiresAt, setExpiresAt] = useState<Date | null>(null);
  const [warningShown, setWarningShown] = useState(false);

  useEffect(() => {
    getPdfInfo(pdfId).then(info => {
      setExpiresAt(new Date(info.expires_at));
    });
  }, [pdfId]);

  useEffect(() => {
    if (!expiresAt) return;

    const checkExpiration = () => {
      const remaining = expiresAt.getTime() - Date.now();

      if (remaining <= 0) {
        showError('Document has expired. Please upload again.');
        return;
      }

      if (remaining < 5 * 60 * 1000 && !warningShown) {
        showWarning('Document will expire in less than 5 minutes.');
        setWarningShown(true);
      }
    };

    const interval = setInterval(checkExpiration, 30000);
    return () => clearInterval(interval);
  }, [expiresAt, warningShown]);
}
```

### 3. Implement Loading States

```typescript
type LoadingState = 'idle' | 'uploading' | 'extracting' | 'summarizing';

function ProcessingIndicator({ state }: { state: LoadingState }) {
  const messages: Record<LoadingState, string> = {
    idle: '',
    uploading: 'Uploading document...',
    extracting: 'Extracting text (this may take a moment)...',
    summarizing: 'Generating summary...',
  };

  if (state === 'idle') return null;

  return (
    <div className="processing-indicator">
      <Spinner />
      <span>{messages[state]}</span>
    </div>
  );
}
```

### 4. Debounce Selection Changes

```typescript
import { useMemo } from 'react';
import debounce from 'lodash/debounce';

function useOCRSelection(pdfId: string, page: number) {
  const [text, setText] = useState('');
  const [loading, setLoading] = useState(false);

  const performOCR = useMemo(
    () =>
      debounce(async (rect: PDFRect) => {
        setLoading(true);
        try {
          const result = await extractText(pdfId, page, rect);
          setText(result.text);
        } catch (error) {
          console.error('OCR failed:', error);
        } finally {
          setLoading(false);
        }
      }, 500), // Wait 500ms after selection stops changing
    [pdfId, page]
  );

  return { text, loading, performOCR };
}
```

### 5. Clean Up Documents

Delete documents when no longer needed:

```typescript
// On component unmount
useEffect(() => {
  return () => {
    if (pdfId) {
      deletePdf(pdfId).catch(console.error);
    }
  };
}, [pdfId]);

// Or provide explicit "Done" button
async function handleFinish() {
  if (pdfId) {
    await deletePdf(pdfId);
  }
  navigateTo('/');
}
```

---

## React Integration Examples

### API Client Hook

```typescript
// hooks/useApi.ts
import { useState, useCallback } from 'react';

interface UseApiOptions<T> {
  onSuccess?: (data: T) => void;
  onError?: (error: Error) => void;
}

export function useApi<T, Args extends unknown[]>(
  apiFunction: (...args: Args) => Promise<T>,
  options: UseApiOptions<T> = {}
) {
  const [data, setData] = useState<T | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<Error | null>(null);

  const execute = useCallback(
    async (...args: Args) => {
      setLoading(true);
      setError(null);
      try {
        const result = await apiFunction(...args);
        setData(result);
        options.onSuccess?.(result);
        return result;
      } catch (err) {
        const error = err instanceof Error ? err : new Error(String(err));
        setError(error);
        options.onError?.(error);
        throw error;
      } finally {
        setLoading(false);
      }
    },
    [apiFunction, options]
  );

  return { data, loading, error, execute };
}

// Usage
function UploadComponent() {
  const { loading, error, execute: upload } = useApi(uploadPDF, {
    onSuccess: (result) => console.log('Uploaded:', result.pdf_id),
    onError: (error) => showToast(error.message),
  });

  return (
    <input
      type="file"
      accept=".pdf"
      disabled={loading}
      onChange={(e) => {
        const file = e.target.files?.[0];
        if (file) upload(file);
      }}
    />
  );
}
```

### Complete Document Processor Component

```tsx
// components/DocumentProcessor.tsx
import React, { useState, useCallback } from 'react';

interface ProcessingResult {
  pdfId: string;
  pageCount: number;
  extractedText: string;
  summary: string;
}

export function DocumentProcessor() {
  const [result, setResult] = useState<ProcessingResult | null>(null);
  const [loading, setLoading] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleFileSelect = useCallback(async (file: File) => {
    setError(null);
    setResult(null);

    try {
      // Upload
      setLoading('Uploading document...');
      const uploadResult = await uploadPDF(file);

      // OCR all pages
      setLoading('Extracting text...');
      const texts: string[] = [];
      for (let page = 1; page <= uploadResult.page_count; page++) {
        setLoading(`Extracting text from page ${page}/${uploadResult.page_count}...`);
        const ocrResult = await extractText(uploadResult.pdf_id, page, {
          x: 0, y: 0, width: 1, height: 1,
        });
        if (ocrResult.text.trim()) {
          texts.push(ocrResult.text);
        }
      }

      // Summarize
      setLoading('Generating summary...');
      const summaryResult = await summarizeTexts(texts);

      setResult({
        pdfId: uploadResult.pdf_id,
        pageCount: uploadResult.page_count,
        extractedText: texts.join('\n\n'),
        summary: summaryResult.summary,
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Processing failed');
    } finally {
      setLoading(null);
    }
  }, []);

  return (
    <div className="document-processor">
      <input
        type="file"
        accept=".pdf"
        disabled={!!loading}
        onChange={(e) => {
          const file = e.target.files?.[0];
          if (file) handleFileSelect(file);
        }}
      />

      {loading && (
        <div className="loading">
          <span className="spinner" />
          {loading}
        </div>
      )}

      {error && <div className="error">{error}</div>}

      {result && (
        <div className="results">
          <h2>Summary</h2>
          <p>{result.summary}</p>

          <details>
            <summary>Full Extracted Text ({result.pageCount} pages)</summary>
            <pre>{result.extractedText}</pre>
          </details>
        </div>
      )}
    </div>
  );
}
```

---

## Quick Reference

### Endpoint Summary

| Method | Endpoint | Description | Rate Limit |
|--------|----------|-------------|------------|
| GET | `/api/health` | Service health check | None |
| POST | `/api/upload-pdf` | Upload PDF document | 10/min |
| POST | `/api/snip-crop` | OCR text extraction | 60/min |
| POST | `/api/summarize` | AI summarization | 10/min |
| GET | `/api/pdf/{id}` | Get document info | None |
| DELETE | `/api/pdf/{id}` | Delete document | None |

### Key Constraints

| Constraint | Value |
|------------|-------|
| Max PDF size | 10 MB |
| Max summarization input | 50,000 characters |
| Document TTL | 1 hour |
| OCR processing time | 6-12 seconds |
| Summarization time | 5-20 seconds |

### Coordinate System

- Origin: Bottom-left (PDF standard)
- All values: 0-1 (normalized)
- Y increases upward

---

*Document Version: 1.0.0*
*Last Updated: 2025-11-30*
