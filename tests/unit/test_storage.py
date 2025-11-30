"""Unit tests for storage service.

Tests storage operations per Constitution Principle VI: "Balanced Testing Strategy".
"""

import pytest
import json
import os
from datetime import datetime, timezone, timedelta
from pathlib import Path

from src.services.storage import StorageService, StorageError


class TestStorageService:
    """Tests for StorageService class."""

    @pytest.fixture
    def storage(self, temp_storage_dir: str) -> StorageService:
        """Create a storage service with temporary directory."""
        return StorageService(storage_path=temp_storage_dir)

    @pytest.mark.asyncio
    async def test_add_document(
        self,
        storage: StorageService,
        sample_pdf_bytes: bytes,
    ) -> None:
        """Test adding a document to storage."""
        document = await storage.add_document(
            pdf_bytes=sample_pdf_bytes,
            filename="test.pdf",
            page_count=5,
        )

        assert document.pdf_id is not None
        assert document.filename == "test.pdf"
        assert document.size == len(sample_pdf_bytes)
        assert document.page_count == 5
        assert document.uploaded_at is not None
        assert document.expires_at > document.uploaded_at

    @pytest.mark.asyncio
    async def test_add_document_generates_unique_id(
        self,
        storage: StorageService,
        sample_pdf_bytes: bytes,
    ) -> None:
        """Test that each document gets a unique ID."""
        doc1 = await storage.add_document(sample_pdf_bytes, "test1.pdf", 1)
        doc2 = await storage.add_document(sample_pdf_bytes, "test2.pdf", 1)

        assert doc1.pdf_id != doc2.pdf_id

    @pytest.mark.asyncio
    async def test_get_document(
        self,
        storage: StorageService,
        sample_pdf_bytes: bytes,
    ) -> None:
        """Test retrieving a document by ID."""
        added = await storage.add_document(sample_pdf_bytes, "test.pdf", 3)
        retrieved = await storage.get_document(added.pdf_id)

        assert retrieved is not None
        assert retrieved.pdf_id == added.pdf_id
        assert retrieved.filename == added.filename
        assert retrieved.size == added.size

    @pytest.mark.asyncio
    async def test_get_document_not_found(
        self,
        storage: StorageService,
    ) -> None:
        """Test retrieving non-existent document returns None."""
        result = await storage.get_document("nonexistent-id")
        assert result is None

    @pytest.mark.asyncio
    async def test_delete_document(
        self,
        storage: StorageService,
        sample_pdf_bytes: bytes,
    ) -> None:
        """Test deleting a document."""
        added = await storage.add_document(sample_pdf_bytes, "test.pdf", 1)

        deleted = await storage.delete_document(added.pdf_id)
        assert deleted is True

        # Verify it's gone
        retrieved = await storage.get_document(added.pdf_id)
        assert retrieved is None

    @pytest.mark.asyncio
    async def test_delete_document_not_found(
        self,
        storage: StorageService,
    ) -> None:
        """Test deleting non-existent document returns False."""
        result = await storage.delete_document("nonexistent-id")
        assert result is False

    @pytest.mark.asyncio
    async def test_cleanup_expired(
        self,
        storage: StorageService,
        sample_pdf_bytes: bytes,
        temp_storage_dir: str,
    ) -> None:
        """Test cleanup of expired documents."""
        # Add document with very short TTL
        doc = await storage.add_document(sample_pdf_bytes, "test.pdf", 1)

        # Manually expire the document in the index
        index_path = Path(temp_storage_dir) / "index.json"
        with open(index_path, "r") as f:
            index = json.load(f)

        # Set expiration to past
        past = datetime.now(timezone.utc) - timedelta(hours=1)
        index["documents"][doc.pdf_id]["expires_at"] = past.isoformat()

        with open(index_path, "w") as f:
            json.dump(index, f)

        # Run cleanup
        removed = await storage.cleanup_expired()
        assert removed == 1

        # Verify document is gone
        retrieved = await storage.get_document(doc.pdf_id)
        assert retrieved is None

    @pytest.mark.asyncio
    async def test_cleanup_keeps_non_expired(
        self,
        storage: StorageService,
        sample_pdf_bytes: bytes,
    ) -> None:
        """Test cleanup preserves non-expired documents."""
        doc = await storage.add_document(sample_pdf_bytes, "test.pdf", 1)

        # Run cleanup (document should not be expired)
        removed = await storage.cleanup_expired()
        assert removed == 0

        # Verify document still exists
        retrieved = await storage.get_document(doc.pdf_id)
        assert retrieved is not None

    @pytest.mark.asyncio
    async def test_sanitize_filename(
        self,
        storage: StorageService,
        sample_pdf_bytes: bytes,
    ) -> None:
        """Test filename sanitization."""
        # Test path traversal attempt
        doc = await storage.add_document(
            sample_pdf_bytes,
            "../../../etc/passwd.pdf",
            1,
        )
        assert "/" not in doc.filename
        assert ".." not in doc.filename
        assert doc.filename.endswith(".pdf")

    @pytest.mark.asyncio
    async def test_sanitize_filename_null_bytes(
        self,
        storage: StorageService,
        sample_pdf_bytes: bytes,
    ) -> None:
        """Test null byte removal from filename."""
        doc = await storage.add_document(
            sample_pdf_bytes,
            "test\x00.pdf",
            1,
        )
        assert "\x00" not in doc.filename

    @pytest.mark.asyncio
    async def test_sanitize_filename_adds_extension(
        self,
        storage: StorageService,
        sample_pdf_bytes: bytes,
    ) -> None:
        """Test that .pdf extension is added if missing."""
        doc = await storage.add_document(
            sample_pdf_bytes,
            "document",
            1,
        )
        assert doc.filename.endswith(".pdf")

    @pytest.mark.asyncio
    async def test_get_file_path(
        self,
        storage: StorageService,
        sample_pdf_bytes: bytes,
    ) -> None:
        """Test getting file path for document."""
        doc = await storage.add_document(sample_pdf_bytes, "test.pdf", 1)

        path = storage.get_file_path(doc.pdf_id)
        assert path is not None
        assert path.exists()

    @pytest.mark.asyncio
    async def test_get_file_path_not_found(
        self,
        storage: StorageService,
    ) -> None:
        """Test file path for non-existent document."""
        path = storage.get_file_path("nonexistent")
        assert path is None


class TestIndexRebuild:
    """Tests for index rebuild functionality per NFR-008."""

    @pytest.fixture
    def storage(self, temp_storage_dir: str) -> StorageService:
        """Create a storage service with temporary directory."""
        return StorageService(storage_path=temp_storage_dir)

    def test_rebuild_index_from_filesystem(
        self,
        storage: StorageService,
        sample_pdf_bytes: bytes,
        temp_storage_dir: str,
    ) -> None:
        """Test index rebuild from filesystem."""
        import uuid

        # Manually create a PDF file without index entry
        pdf_id = str(uuid.uuid4())
        pdf_path = Path(temp_storage_dir) / f"{pdf_id}.pdf"
        with open(pdf_path, "wb") as f:
            f.write(sample_pdf_bytes)

        # Delete the index file
        index_path = Path(temp_storage_dir) / "index.json"
        if index_path.exists():
            index_path.unlink()

        # Create new storage instance (should rebuild index)
        new_storage = StorageService(storage_path=temp_storage_dir)

        # The file should be in the rebuilt index
        index = new_storage._read_index()
        assert pdf_id in index["documents"]

    def test_rebuild_removes_invalid_files(
        self,
        temp_storage_dir: str,
    ) -> None:
        """Test that rebuild removes files without valid UUID names."""
        # Create a file with invalid name
        invalid_path = Path(temp_storage_dir) / "not-a-uuid.pdf"
        invalid_path.write_bytes(b"%PDF-1.4\ntest")

        # Create storage (triggers rebuild since no index)
        storage = StorageService(storage_path=temp_storage_dir)

        # The invalid file should be removed
        assert not invalid_path.exists()

    def test_rebuild_with_corrupted_index(
        self,
        temp_storage_dir: str,
        sample_pdf_bytes: bytes,
    ) -> None:
        """Test rebuild when index is corrupted."""
        import uuid

        # Create a valid PDF file
        pdf_id = str(uuid.uuid4())
        pdf_path = Path(temp_storage_dir) / f"{pdf_id}.pdf"
        with open(pdf_path, "wb") as f:
            f.write(sample_pdf_bytes)

        # Create corrupted index
        index_path = Path(temp_storage_dir) / "index.json"
        with open(index_path, "w") as f:
            f.write("not valid json{{{")

        # Create storage (should detect corruption and rebuild)
        storage = StorageService(storage_path=temp_storage_dir)

        # The file should be in the rebuilt index
        index = storage._read_index()
        assert pdf_id in index["documents"]
