"""Application configuration using Pydantic BaseSettings."""

from typing import List
from pydantic_settings import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # Server Configuration
    host: str = Field(default="0.0.0.0", description="Server host")
    port: int = Field(default=8000, description="Server port")

    # Storage Configuration
    pdf_store_path: str = Field(
        default="/home/dlvaayuai/storage/med_asst/pdf_store",
        description="Path to PDF storage directory"
    )
    pdf_ttl_seconds: int = Field(
        default=3600,
        description="PDF document TTL in seconds (default: 1 hour)"
    )

    # OCR Configuration
    ocr_dpi: int = Field(default=300, description="DPI for PDF to image conversion")
    ocr_model_id: str = Field(
        default="allenai/olmOCR-2-7B-1025",
        description="HuggingFace model ID for OCR"
    )
    ocr_processor_id: str = Field(
        default="Qwen/Qwen2.5-VL-7B-Instruct",
        description="HuggingFace processor ID for OCR"
    )

    # Summarization Configuration
    summarization_provider: str = Field(
        default="ollama",
        description="Summarization provider (ollama, openai, anthropic)"
    )
    ollama_base_url: str = Field(
        default="http://localhost:11434",
        description="Ollama API base URL"
    )
    ollama_model: str = Field(
        default="gpt-oss:120b",
        description="Ollama model name"
    )

    # CORS Configuration
    cors_origins: str = Field(
        default="http://localhost:3000",
        description="Comma-separated list of allowed CORS origins"
    )

    # Rate Limiting
    rate_limit_upload: str = Field(
        default="10/minute",
        description="Rate limit for upload endpoint"
    )
    rate_limit_ocr: str = Field(
        default="60/minute",
        description="Rate limit for OCR endpoint"
    )
    rate_limit_summarize: str = Field(
        default="10/minute",
        description="Rate limit for summarize endpoint"
    )

    # Logging
    log_level: str = Field(default="INFO", description="Log level")

    @property
    def cors_origins_list(self) -> List[str]:
        """Parse CORS origins into a list."""
        return [origin.strip() for origin in self.cors_origins.split(",")]

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False


# Global settings instance
settings = Settings()
