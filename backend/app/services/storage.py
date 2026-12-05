import hashlib
import re
import uuid
from abc import ABC, abstractmethod
from pathlib import Path

from app.core.config import get_settings


class StorageBackend(ABC):
    """Modular file storage interface so local storage can be swapped for S3/GCS later."""

    @abstractmethod
    def save_file(self, organization_id: str, filename: str, content: bytes) -> tuple[str, str]:
        """Save bytes and return (relative_storage_key, sha256_hash)."""

    @abstractmethod
    def read_file(self, storage_key: str) -> bytes:
        """Read bytes for a stored file."""

    @abstractmethod
    def delete_file(self, storage_key: str) -> None:
        """Delete a stored file if it exists."""

    @abstractmethod
    def resolve_path(self, storage_key: str) -> Path:
        """Return safe local path if applicable."""


class LocalStorageBackend(StorageBackend):
    def __init__(self, base_dir: str | Path):
        self.base_dir = Path(base_dir).resolve()
        self.base_dir.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _sanitize_filename(filename: str) -> str:
        name = Path(filename).name
        cleaned = re.sub(r"[^a-zA-Z0-9._-]", "_", name).strip("._")
        return cleaned or "document.bin"

    def save_file(self, organization_id: str, filename: str, content: bytes) -> tuple[str, str]:
        safe_org = re.sub(r"[^a-zA-Z0-9_-]", "", organization_id) or "default"
        safe_name = self._sanitize_filename(filename)
        unique_name = f"{uuid.uuid4().hex}_{safe_name}"
        rel_key = f"{safe_org}/{unique_name}"
        dest = (self.base_dir / rel_key).resolve()

        if not str(dest).startswith(str(self.base_dir)):
            raise ValueError("Invalid storage path")

        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(content)
        sha256 = hashlib.sha256(content).hexdigest()
        return rel_key, sha256

    def resolve_path(self, storage_key: str) -> Path:
        target = (self.base_dir / storage_key).resolve()
        if not str(target).startswith(str(self.base_dir)):
            raise ValueError("Path traversal blocked")
        return target

    def read_file(self, storage_key: str) -> bytes:
        target = self.resolve_path(storage_key)
        if not target.exists():
            raise FileNotFoundError(f"Stored file missing: {storage_key}")
        return target.read_bytes()

    def delete_file(self, storage_key: str) -> None:
        try:
            target = self.resolve_path(storage_key)
            if target.exists() and target.is_file():
                target.unlink()
        except Exception:
            pass


def get_storage_backend() -> StorageBackend:
    settings = get_settings()
    return LocalStorageBackend(settings.STORAGE_DIR)
