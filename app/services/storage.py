from __future__ import annotations

import io
import uuid
from abc import ABC, abstractmethod
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from fastapi import UploadFile


class BaseStorage(ABC):
    @abstractmethod
    async def get_url(self, stored_name: str) -> str:
        """Returns a URL to access the stored file."""
        pass


class FileStorage(BaseStorage):
    def __init__(self, upload_dir: Path, max_upload_size_bytes: int) -> None:
        self.upload_dir = upload_dir
        self.max_upload_size_bytes = max_upload_size_bytes
        self.upload_dir.mkdir(parents=True, exist_ok=True)

    async def save_upload(self, upload: UploadFile) -> tuple[str, bytes]:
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
        return stored_name, content

    async def get_url(self, stored_name: str) -> str:
        return f"/docs/{stored_name}"


class S3Storage(BaseStorage):
    def __init__(
        self, 
        bucket_name: str, 
        region_name: str, 
        access_key: str, 
        secret_key: str,
        max_upload_size_bytes: int
    ) -> None:
        import boto3
        self.bucket_name = bucket_name
        self.max_upload_size_bytes = max_upload_size_bytes
        self.s3 = boto3.client(
            "s3",
            region_name=region_name,
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key,
        )

    async def save_upload(self, upload: UploadFile) -> tuple[str, bytes]:
        content = await upload.read()
        if not content:
            raise ValueError("The uploaded file is empty.")
        if len(content) > self.max_upload_size_bytes:
            raise ValueError("File exceeds the upload limit.")

        safe_name = Path(upload.filename or "upload.bin").name
        stored_name = f"invoices/{uuid.uuid4().hex[:10]}-{safe_name}"

        # Upload to S3
        self.s3.put_object(
            Bucket=self.bucket_name,
            Key=stored_name,
            Body=content,
            ContentType=upload.content_type,
        )
        
        return stored_name, content

    async def get_url(self, stored_name: str) -> str:
        return self.s3.generate_presigned_url(
            "get_object",
            Params={"Bucket": self.bucket_name, "Key": stored_name},
            ExpiresIn=3600,
        )
