"""Storage service for PDF document management.

Implements:
- FR-007: Store uploaded documents with configurable TTL
- FR-024: Automatic cleanup after TTL expiration (every 60 seconds)
- FR-024a: Remove expired documents within 5 minutes of TTL expiration
- FR-030: Handle storage failures gracefully with 503 error
- NFR-008: Rebuild storage index from filesystem if corrupted
"""

import asyncio
import json
import os
import shutil
import uuid
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Optional
import fcntl

from src.config import settings
from src.models.pdf_document import PDFDocument
from src.api.middleware.logging import structured_logger


class StorageError(Exception):
    """Raised when storage operations fail."""

    pass


class StorageService:
    """Service for managing PDF document storage.

    Uses filesystem storage with a JSON index file for metadata.
    Supports atomic writes and index recovery.
    """

    def __init__(self, storage_path: Optional[str] = None):
        """Initialize storage service.

        Args:
            storage_path: Path to storage directory. Uses settings if not provided.
        """
        self.storage_path = Path(storage_path or settings.pdf_store_path)
        self.index_path = self.storage_path / "index.json"
        self._cleanup_task: Optional[asyncio.Task] = None
        self._ensure_storage_dir()

    def _ensure_storage_dir(self) -> None:
        """Ensure storage directory exists."""
        try:
            self.storage_path.mkdir(parents=True, exist_ok=True)
        except OSError as e:
            structured_logger.log_error(
                "Failed to create storage directory",
                path=str(self.storage_path),
                error_type=type(e).__name__,
            )
            raise StorageError("Storage service temporarily unavailable") from e

    def _read_index(self) -> dict:
        """Read the index file, rebuilding if corrupted.

        Returns:
            Index data as dictionary with 'documents' key.
        """
        if not self.index_path.exists():
            return {"documents": {}, "last_cleanup": None}

        try:
            with open(self.index_path, "r") as f:
                data = json.load(f)
                if "documents" not in data:
                    raise ValueError("Invalid index structure")
                return data
        except (json.JSONDecodeError, ValueError) as e:
            structured_logger.log_error(
                "Index file corrupted, rebuilding",
                error_type=type(e).__name__,
            )
            return self._rebuild_index()

    def _rebuild_index(self) -> dict:
        """Rebuild index from filesystem per NFR-008.

        Scans storage directory for PDF files and reconstructs metadata.
        Orphaned files without valid metadata are cleaned up.

        Returns:
            Reconstructed index data.
        """
        structured_logger.log_event("Rebuilding storage index from filesystem")
        documents = {}

        for pdf_file in self.storage_path.glob("*.pdf"):
            pdf_id = pdf_file.stem

            # Validate UUID format
            try:
                uuid.UUID(pdf_id)
            except ValueError:
                # Not a valid UUID, remove orphaned file
                structured_logger.log_event("Removing orphaned file", filename=pdf_file.name)
                pdf_file.unlink(missing_ok=True)
                continue

            # Create minimal document entry
            # Note: Some metadata may be lost (original filename, page_count)
            stat = pdf_file.stat()
            uploaded_at = datetime.fromtimestamp(stat.st_ctime, tz=timezone.utc)
            expires_at = uploaded_at + timedelta(seconds=settings.pdf_ttl_seconds)

            # If already expired, remove
            if datetime.now(timezone.utc) > expires_at:
                structured_logger.log_event("Removing expired file during rebuild", pdf_id=pdf_id)
                pdf_file.unlink(missing_ok=True)
                continue

            documents[pdf_id] = {
                "pdf_id": pdf_id,
                "filename": f"recovered_{pdf_id}.pdf",
                "size": stat.st_size,
                "page_count": 1,  # Unknown, default to 1
                "uploaded_at": uploaded_at.isoformat(),
                "expires_at": expires_at.isoformat(),
                "file_path": str(pdf_file),
            }

        index_data = {"documents": documents, "last_cleanup": datetime.now(timezone.utc).isoformat()}
        self._write_index(index_data)
        structured_logger.log_event("Index rebuilt", document_count=len(documents))
        return index_data

    def _write_index(self, data: dict) -> None:
        """Write index file atomically.

        Uses write-to-temp-then-rename pattern for atomic updates.
        """
        temp_path = self.index_path.with_suffix(".tmp")
        try:
            with open(temp_path, "w") as f:
                # Acquire exclusive lock for atomic write
                fcntl.flock(f.fileno(), fcntl.LOCK_EX)
                json.dump(data, f, indent=2)
                f.flush()
                os.fsync(f.fileno())
                fcntl.flock(f.fileno(), fcntl.LOCK_UN)

            # Atomic rename
            temp_path.rename(self.index_path)
        except OSError as e:
            temp_path.unlink(missing_ok=True)
            structured_logger.log_error(
                "Failed to write index",
                error_type=type(e).__name__,
            )
            raise StorageError("Storage service temporarily unavailable") from e

    async def add_document(
        self,
        pdf_bytes: bytes,
        filename: str,
        page_count: int,
    ) -> PDFDocument:
        """Add a new PDF document to storage.

        Args:
            pdf_bytes: PDF file content
            filename: Original filename (will be sanitized)
            page_count: Number of pages in the PDF

        Returns:
            PDFDocument with assigned ID and metadata

        Raises:
            StorageError: If storage operation fails
        """
        pdf_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc)
        expires_at = now + timedelta(seconds=settings.pdf_ttl_seconds)

        # Sanitize filename
        safe_filename = self._sanitize_filename(filename)

        # Create document metadata
        file_path = self.storage_path / f"{pdf_id}.pdf"
        document = PDFDocument(
            pdf_id=pdf_id,
            filename=safe_filename,
            size=len(pdf_bytes),
            page_count=page_count,
            uploaded_at=now,
            expires_at=expires_at,
            file_path=str(file_path),
        )

        try:
            # Write PDF file
            with open(file_path, "wb") as f:
                f.write(pdf_bytes)

            # Update index
            index = self._read_index()
            index["documents"][pdf_id] = json.loads(document.model_dump_json())
            self._write_index(index)

            structured_logger.log_event(
                "Document stored",
                pdf_id=pdf_id,
                size=len(pdf_bytes),
                page_count=page_count,
            )
            return document

        except OSError as e:
            # Cleanup partial write
            file_path.unlink(missing_ok=True)
            structured_logger.log_error(
                "Failed to store document",
                pdf_id=pdf_id,
                error_type=type(e).__name__,
            )
            raise StorageError("Storage service temporarily unavailable") from e

    async def get_document(self, pdf_id: str) -> Optional[PDFDocument]:
        """Get document metadata by ID.

        Args:
            pdf_id: Document identifier

        Returns:
            PDFDocument if found and not expired, None otherwise
        """
        try:
            index = self._read_index()
            doc_data = index["documents"].get(pdf_id)

            if not doc_data:
                return None

            # Parse and check expiration
            document = PDFDocument(**doc_data)
            if datetime.now(timezone.utc) > document.expires_at:
                # Document expired, remove it
                await self.delete_document(pdf_id)
                return None

            # Verify file exists
            if not Path(document.file_path).exists():
                # File missing, remove from index
                await self.delete_document(pdf_id)
                return None

            return document

        except StorageError:
            raise
        except Exception as e:
            structured_logger.log_error(
                "Failed to get document",
                pdf_id=pdf_id,
                error_type=type(e).__name__,
            )
            raise StorageError("Storage service temporarily unavailable") from e

    async def delete_document(self, pdf_id: str) -> bool:
        """Delete a document by ID.

        Args:
            pdf_id: Document identifier

        Returns:
            True if document was deleted, False if not found
        """
        try:
            index = self._read_index()
            doc_data = index["documents"].get(pdf_id)

            if not doc_data:
                return False

            # Remove file
            file_path = Path(doc_data.get("file_path", ""))
            if file_path.exists():
                file_path.unlink()

            # Update index
            del index["documents"][pdf_id]
            self._write_index(index)

            structured_logger.log_event("Document deleted", pdf_id=pdf_id)
            return True

        except OSError as e:
            structured_logger.log_error(
                "Failed to delete document",
                pdf_id=pdf_id,
                error_type=type(e).__name__,
            )
            raise StorageError("Storage service temporarily unavailable") from e

    async def cleanup_expired(self) -> int:
        """Remove all expired documents.

        Per FR-024a: Must remove documents within 5 minutes of TTL expiration.

        Returns:
            Number of documents cleaned up
        """
        try:
            index = self._read_index()
            now = datetime.now(timezone.utc)
            expired_ids = []

            for pdf_id, doc_data in index["documents"].items():
                expires_at = datetime.fromisoformat(doc_data["expires_at"])
                if now > expires_at:
                    expired_ids.append(pdf_id)

            # Delete expired documents
            for pdf_id in expired_ids:
                file_path = Path(index["documents"][pdf_id].get("file_path", ""))
                if file_path.exists():
                    file_path.unlink(missing_ok=True)
                del index["documents"][pdf_id]

            # Update index with cleanup timestamp
            index["last_cleanup"] = now.isoformat()
            self._write_index(index)

            if expired_ids:
                structured_logger.log_event(
                    "Cleanup completed",
                    removed_count=len(expired_ids),
                )

            return len(expired_ids)

        except Exception as e:
            structured_logger.log_error(
                "Cleanup failed",
                error_type=type(e).__name__,
            )
            return 0

    def _sanitize_filename(self, filename: str) -> str:
        """Sanitize filename to prevent path traversal attacks.

        Args:
            filename: Original filename

        Returns:
            Sanitized filename safe for storage
        """
        # Remove path components
        name = os.path.basename(filename)

        # Remove null bytes and other dangerous characters
        name = name.replace("\x00", "").replace("/", "_").replace("\\", "_")

        # Limit length
        if len(name) > 255:
            name = name[:255]

        # Ensure it has .pdf extension
        if not name.lower().endswith(".pdf"):
            name += ".pdf"

        return name or "document.pdf"

    async def start_cleanup_task(self) -> None:
        """Start the background cleanup task.

        Per FR-024: Cleanup runs every 60 seconds.
        """
        if self._cleanup_task is not None:
            return

        async def cleanup_loop():
            while True:
                await asyncio.sleep(60)  # Run every 60 seconds
                await self.cleanup_expired()

        self._cleanup_task = asyncio.create_task(cleanup_loop())
        structured_logger.log_event("Cleanup task started")

    async def stop_cleanup_task(self) -> None:
        """Stop the background cleanup task."""
        if self._cleanup_task is not None:
            self._cleanup_task.cancel()
            try:
                await self._cleanup_task
            except asyncio.CancelledError:
                pass
            self._cleanup_task = None
            structured_logger.log_event("Cleanup task stopped")

    def get_file_path(self, pdf_id: str) -> Optional[Path]:
        """Get the filesystem path for a document.

        Args:
            pdf_id: Document identifier

        Returns:
            Path to PDF file if exists, None otherwise
        """
        file_path = self.storage_path / f"{pdf_id}.pdf"
        return file_path if file_path.exists() else None


# Global storage service instance
storage_service = StorageService()
