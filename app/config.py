from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

# Load simple .env (if present) to populate os.environ BEFORE settings class is initialized
_env_path = Path(__file__).resolve().parent.parent / ".env"
if _env_path.exists():
    for _line in _env_path.read_text(encoding="utf-8").splitlines():
        _line = _line.strip()
        if not _line or _line.startswith("#"):
            continue
        if "=" in _line:
            _k, _v = _line.split("=", 1)
            os.environ.setdefault(_k.strip(), _v.strip().strip('"').strip("'"))



@dataclass(slots=True)
class Settings:
    app_name: str = os.getenv("APP_NAME", "Invoice OCR Studio")
    database_path: Path = Path(os.getenv("DATABASE_PATH", "data/invoices.db"))
    upload_dir: Path = Path(os.getenv("UPLOAD_DIR", "data/uploads"))
    max_upload_size_mb: int = int(os.getenv("MAX_UPLOAD_SIZE_MB", "10"))
    enable_image_ocr: bool = os.getenv("ENABLE_IMAGE_OCR", "true").lower() == "true"
    tesseract_cmd: str | None = os.getenv("TESSERACT_CMD") or None
    secret_key: str = os.getenv("SECRET_KEY", "7b9d6e4f3c2a1b0d9e8f7a6b5c4d3e2f1a0b9c8d7e6f5a4b3c2d1e0f")
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 60 * 24  # 24 hours
    admin_token: str = os.getenv("ADMIN_TOKEN", "super-secret-admin-token")
    storage_type: str = os.getenv("STORAGE_TYPE", "local")  # "local" or "s3"
    aws_region: str = os.getenv("AWS_REGION", "us-east-1")
    aws_access_key: str | None = os.getenv("AWS_ACCESS_KEY_ID")
    aws_secret_key: str | None = os.getenv("AWS_SECRET_ACCESS_KEY")
    s3_bucket: str | None = os.getenv("AWS_STORAGE_BUCKET_NAME")

    @property
    def max_upload_size_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024


settings = Settings()
