from __future__ import annotations

import uuid
from pathlib import Path

from fastapi import UploadFile


class FileStorage:
    def __init__(self, upload_dir: Path, max_upload_size_bytes: int) -> None:
        self.upload_dir = upload_dir
        self.max_upload_size_bytes = max_upload_size_bytes
        self.upload_dir.mkdir(parents=True, exist_ok=True)

    async def save_upload(self, upload: UploadFile) -> tuple[Path, bytes]:
        content = await upload.read()
        if not content:
            raise ValueError("The uploaded file is empty.")
        if len(content) > self.max_upload_size_bytes:
            raise ValueError(
                f"File exceeds the {self.max_upload_size_bytes // (1024 * 1024)} MB upload limit."
            )

        safe_name = Path(upload.filename or "upload.bin").name
        stem = Path(safe_name).stem or "invoice"
        suffix = Path(safe_name).suffix or ".bin"
        stored_name = f"{stem}-{uuid.uuid4().hex[:10]}{suffix}"
        destination = self.upload_dir / stored_name
        destination.write_bytes(content)
        return destination, content
