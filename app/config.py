from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(slots=True)
class Settings:
    app_name: str = os.getenv("APP_NAME", "Invoice OCR Studio")
    database_path: Path = Path(os.getenv("DATABASE_PATH", "data/invoices.db"))
    upload_dir: Path = Path(os.getenv("UPLOAD_DIR", "data/uploads"))
    max_upload_size_mb: int = int(os.getenv("MAX_UPLOAD_SIZE_MB", "10"))
    enable_image_ocr: bool = os.getenv("ENABLE_IMAGE_OCR", "true").lower() == "true"
    tesseract_cmd: str | None = os.getenv("TESSERACT_CMD") or None

    @property
    def max_upload_size_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024


settings = Settings()
