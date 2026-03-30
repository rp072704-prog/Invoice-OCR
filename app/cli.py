from __future__ import annotations

import argparse
import json
import mimetypes
import uuid
from datetime import datetime, timezone
from pathlib import Path

from app.config import settings
from app.models import InvoiceRecord
from app.repository import InvoiceRepository
from app.services.invoice_parser import InvoiceParser
from app.services.text_extractor import TextExtractor


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Parse an invoice file from the terminal.")
    parser.add_argument("path", type=Path, help="Path to the invoice file")
    parser.add_argument(
        "--save",
        action="store_true",
        help="Persist the parsed record to the local SQLite database",
    )
    return parser


def main() -> None:
    args = build_parser().parse_args()
    file_path: Path = args.path
    if not file_path.exists():
        raise SystemExit(f"File not found: {file_path}")

    extractor = TextExtractor(
        enable_image_ocr=settings.enable_image_ocr,
        tesseract_cmd=settings.tesseract_cmd,
    )
    parser = InvoiceParser()
    content = file_path.read_bytes()
    content_type = mimetypes.guess_type(file_path.name)[0] or "application/octet-stream"
    extracted = extractor.extract(file_path, content, content_type)
    invoice = parser.parse(extracted.text)

    record = InvoiceRecord(
        id=uuid.uuid4().hex,
        filename=file_path.name,
        content_type=content_type,
        created_at=datetime.now(timezone.utc),
        provider=extracted.source,
        invoice=invoice,
        raw_text=extracted.text,
        warnings=extracted.warnings,
    )

    if args.save:
        repository = InvoiceRepository(settings.database_path)
        repository.save(record)

    print(json.dumps(record.model_dump(mode="json"), indent=2))


if __name__ == "__main__":
    main()
