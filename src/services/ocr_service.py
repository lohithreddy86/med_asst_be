"""OCR service for text extraction from PDF regions.

Implements:
- FR-012: Convert PDF pages to images at 300 DPI
- FR-013: Convert normalized coordinates to pixel coordinates
- FR-014: Perform OCR on cropped image region
- NFR-007: Degraded mode if OCR model fails to load

Uses olmOCR-2-7B-1025 model via transformers per ocr_readme.md.
"""

import base64
import io
import uuid
from pathlib import Path
from typing import Optional, Tuple, Dict, Any
from io import BytesIO

from PIL import Image

from src.config import settings
from src.utils.coordinates import normalized_to_pixels, NormalizedRect
from src.api.middleware.logging import structured_logger


class OCRServiceError(Exception):
    """Raised when OCR operations fail."""

    pass


class OCRService:
    """Service for OCR text extraction using olmOCR model.

    Loads the model at initialization (should be called during app startup).
    Provides degraded mode status if model fails to load.
    """

    def __init__(self):
        """Initialize OCR service."""
        self._model = None
        self._processor = None
        self._model_loaded = False
        self._load_error: Optional[str] = None
        self._device = None

    @property
    def is_model_loaded(self) -> bool:
        """Check if OCR model is ready."""
        return self._model_loaded

    @property
    def load_error(self) -> Optional[str]:
        """Get model loading error if any."""
        return self._load_error

    def load_model(self) -> bool:
        """Load the OCR model.

        Per ocr_readme.md:
        - Model: allenai/olmOCR-2-7B-1025
        - Processor: Qwen/Qwen2.5-VL-7B-Instruct
        - Uses Qwen2_5_VLForConditionalGeneration (NOT Qwen2VLForConditionalGeneration)
        - Uses device_map="auto" for multi-GPU distribution

        Returns:
            True if model loaded successfully, False otherwise.
        """
        try:
            import torch
            from transformers import AutoProcessor, Qwen2_5_VLForConditionalGeneration

            structured_logger.log_event(
                "Loading OCR model",
                model_id=settings.ocr_model_id,
                processor_id=settings.ocr_processor_id,
            )

            # Load processor from Qwen base model
            self._processor = AutoProcessor.from_pretrained(
                settings.ocr_processor_id,
            )

            # Load model with automatic device mapping
            # Using Qwen2_5_VLForConditionalGeneration per ocr_readme.md
            self._model = Qwen2_5_VLForConditionalGeneration.from_pretrained(
                settings.ocr_model_id,
                torch_dtype=torch.bfloat16,
                device_map="auto",
                trust_remote_code=True,
            )

            # Get device info
            if torch.cuda.is_available():
                self._device = "cuda"
            else:
                self._device = "cpu"

            self._model_loaded = True
            self._load_error = None

            structured_logger.log_event(
                "OCR model loaded successfully",
                device=self._device,
            )
            return True

        except Exception as e:
            self._model_loaded = False
            self._load_error = str(e)
            structured_logger.log_error(
                "Failed to load OCR model",
                error_type=type(e).__name__,
                error_message=str(e),
            )
            return False

    def unload_model(self) -> None:
        """Release model resources."""
        if self._model is not None:
            del self._model
            self._model = None

        if self._processor is not None:
            del self._processor
            self._processor = None

        self._model_loaded = False
        self._device = None

        # Force garbage collection
        try:
            import torch
            import gc

            gc.collect()
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
        except ImportError:
            pass

        structured_logger.log_event("OCR model unloaded")

    def _image_to_base64(self, image: Image.Image) -> str:
        """Convert PIL Image to base64 string.

        Args:
            image: PIL Image object

        Returns:
            Base64-encoded string of the image
        """
        buffered = io.BytesIO()
        image.save(buffered, format="PNG")
        return base64.standard_b64encode(buffered.getvalue()).decode("utf-8")

    def _parse_ocr_output(self, output: str) -> Tuple[Dict[str, Any], str]:
        """Parse model output into metadata and text.

        Per ocr_readme.md, the model outputs YAML-formatted metadata
        followed by the extracted text.

        Args:
            output: Raw model output string

        Returns:
            Tuple of (metadata dict, extracted text)
        """
        metadata: Dict[str, Any] = {
            "primary_language": "en",
            "is_rotation_valid": True,
            "rotation_correction": 0,
            "is_table": False,
            "is_diagram": False,
        }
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
                            metadata["primary_language"] = value
                        elif key == "is_rotation_valid":
                            metadata["is_rotation_valid"] = value.lower() == "true"
                        elif key == "rotation_correction":
                            try:
                                metadata["rotation_correction"] = int(value)
                            except ValueError:
                                pass
                        elif key == "is_table":
                            metadata["is_table"] = value.lower() == "true"
                        elif key == "is_diagram":
                            metadata["is_diagram"] = value.lower() == "true"

        return metadata, text

    async def extract_text(
        self,
        image: Image.Image,
        rect: Optional[NormalizedRect] = None,
    ) -> str:
        """Extract text from an image using OCR.

        Args:
            image: PIL Image to process (full page or pre-cropped region)
            rect: Optional normalized rect to crop before OCR

        Returns:
            Extracted text (may be empty if no text found)

        Raises:
            OCRServiceError: If model not loaded or extraction fails
        """
        if not self._model_loaded:
            raise OCRServiceError("OCR model not loaded. Service in degraded mode.")

        try:
            import torch
            from olmocr.prompts import build_no_anchoring_v4_yaml_prompt

            # Crop image if rect provided
            if rect is not None:
                image = self._crop_image(image, rect)

            # Resize if needed (max 1288 pixels per ocr_readme.md)
            image = self._resize_for_ocr(image)

            # Ensure image is RGB
            if image.mode != "RGB":
                image = image.convert("RGB")

            # Convert image to base64 for message format
            image_base64 = self._image_to_base64(image)

            # Build prompt using olmocr's prompt builder
            prompt = build_no_anchoring_v4_yaml_prompt()

            # Construct message with image_url type per ocr_readme.md
            messages = [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/png;base64,{image_base64}"
                            },
                        },
                    ],
                }
            ]

            # Process inputs
            text_input = self._processor.apply_chat_template(
                messages, tokenize=False, add_generation_prompt=True
            )
            inputs = self._processor(
                text=[text_input],
                images=[image],
                return_tensors="pt",
                padding=True,
            ).to(self._model.device)

            # Generate with temperature for better results
            with torch.no_grad():
                output_ids = self._model.generate(
                    **inputs,
                    max_new_tokens=2048,
                    temperature=0.1,
                    do_sample=True,
                )

            # Decode output (skip input tokens)
            generated_ids = output_ids[0][inputs.input_ids.shape[1]:]
            raw_output = self._processor.decode(generated_ids, skip_special_tokens=True)

            # Parse the output to extract metadata and text
            metadata, extracted_text = self._parse_ocr_output(raw_output)

            # Log metadata for debugging
            structured_logger.log_event(
                "OCR extraction completed",
                primary_language=metadata.get("primary_language"),
                is_table=metadata.get("is_table"),
            )

            return extracted_text.strip()

        except Exception as e:
            structured_logger.log_error(
                "OCR extraction failed",
                error_type=type(e).__name__,
                error_message=str(e),
            )
            raise OCRServiceError(f"OCR processing failed: {str(e)}") from e

    def _crop_image(self, image: Image.Image, rect: NormalizedRect) -> Image.Image:
        """Crop image to specified region.

        Args:
            image: Full page image
            rect: Normalized rectangle coordinates

        Returns:
            Cropped PIL Image
        """
        # Convert normalized to pixel coordinates
        pixel_coords = normalized_to_pixels(
            rect=dict(rect),  # type: ignore
            page_width=image.width,
            page_height=image.height,
        )

        # Crop using PIL (left, upper, right, lower)
        cropped = image.crop((
            pixel_coords["left"],
            pixel_coords["top"],
            pixel_coords["right"],
            pixel_coords["bottom"],
        ))

        return cropped

    def _resize_for_ocr(
        self,
        image: Image.Image,
        max_dimension: int = 1288,
    ) -> Image.Image:
        """Resize image if needed for OCR model.

        Per research.md: Maximum input image size is 1288 pixels.

        Args:
            image: Input image
            max_dimension: Maximum allowed dimension

        Returns:
            Resized image (or original if already within limits)
        """
        width, height = image.size
        max_current = max(width, height)

        if max_current <= max_dimension:
            return image

        # Calculate scale factor
        scale = max_dimension / max_current
        new_width = int(width * scale)
        new_height = int(height * scale)

        return image.resize((new_width, new_height), Image.Resampling.LANCZOS)

    def get_model_info(self) -> dict:
        """Get information about the OCR model.

        Returns:
            Dict with model status and info
        """
        info = {
            "model_id": settings.ocr_model_id,
            "processor_id": settings.ocr_processor_id,
            "loaded": self._model_loaded,
            "device": self._device,
        }

        if self._load_error:
            info["load_error"] = self._load_error

        return info

    def get_gpu_info(self) -> dict:
        """Get GPU information for health reporting.

        Returns:
            Dict with GPU status and memory info
        """
        try:
            import torch

            if not torch.cuda.is_available():
                return {
                    "gpu_available": False,
                    "gpu_memory_used": None,
                    "gpu_memory_total": None,
                }

            # Get memory info for first GPU
            memory_allocated = torch.cuda.memory_allocated(0)
            memory_reserved = torch.cuda.memory_reserved(0)
            memory_total = torch.cuda.get_device_properties(0).total_memory

            return {
                "gpu_available": True,
                "gpu_memory_used": f"{memory_allocated / (1024**3):.1f}GB",
                "gpu_memory_total": f"{memory_total / (1024**3):.1f}GB",
                "gpu_memory_reserved": f"{memory_reserved / (1024**3):.1f}GB",
                "gpu_name": torch.cuda.get_device_name(0),
            }

        except Exception as e:
            return {
                "gpu_available": False,
                "gpu_error": str(e),
            }


# Global OCR service instance
ocr_service = OCRService()
