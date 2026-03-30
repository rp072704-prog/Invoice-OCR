from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import UploadFile

from app.models import InvoiceRecord
from app.repository import InvoiceRepository
from app.services.invoice_parser import InvoiceParser
from app.services.storage import FileStorage
from app.services.text_extractor import TextExtractor


class InvoiceService:
    def __init__(
        self,
        repository: InvoiceRepository,
        storage: FileStorage,
        extractor: TextExtractor,
        parser: InvoiceParser,
    ) -> None:
        self.repository = repository
        self.storage = storage
        self.extractor = extractor
        self.parser = parser

    async def process_upload(self, upload: UploadFile, owner_id: str) -> InvoiceRecord:
        saved_path, content = await self.storage.save_upload(upload)
        extracted = self.extractor.extract(saved_path, content, upload.content_type)
        invoice = self.parser.parse(extracted)

        record = InvoiceRecord(
            id=uuid.uuid4().hex,
            owner_id=owner_id,
            filename=upload.filename or saved_path.name,
            content_type=upload.content_type or "application/octet-stream",
            created_at=datetime.now(timezone.utc),
            provider=extracted.source,
            stored_name=saved_path.name,
            invoice=invoice,
            raw_text=extracted.text,
            warnings=extracted.warnings,
        )
        self.repository.save(record)
        return record
