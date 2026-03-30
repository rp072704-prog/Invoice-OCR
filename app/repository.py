from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

from app.models import InvoiceRecord


class InvoiceRepository:
    def __init__(self, database_path: Path) -> None:
        self.database_path = database_path
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._ensure_schema()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        return connection

    def _ensure_schema(self) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS invoices (
                    id TEXT PRIMARY KEY,
                    filename TEXT NOT NULL,
                    content_type TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    provider TEXT NOT NULL,
                    stored_name TEXT NOT NULL,
                    invoice_json TEXT NOT NULL,
                    raw_text TEXT NOT NULL,
                    warnings_json TEXT NOT NULL
                )
                """
            )
            connection.commit()

    def save(self, record: InvoiceRecord) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                INSERT OR REPLACE INTO invoices (
                    id,
                    filename,
                    content_type,
                    created_at,
                    provider,
                    invoice_json,
                    raw_text,
                    warnings_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    record.id,
                    record.filename,
                    record.content_type,
                    record.created_at.isoformat(),
                    record.provider,
                    record.stored_name,
                    record.invoice.model_dump_json(),
                    record.raw_text,
                    json.dumps(record.warnings),
                ),
            )
            connection.commit()

    def list_recent(self, limit: int = 24, query: str | None = None) -> list[InvoiceRecord]:
        with self._connect() as connection:
            if query:
                like_query = f"%{query}%"
                rows = connection.execute(
                    """
                    SELECT *
                    FROM invoices
                    WHERE filename LIKE ? OR provider LIKE ?
                    ORDER BY created_at DESC
                    LIMIT ?
                    """,
                    (like_query, like_query, limit),
                ).fetchall()
            else:
                rows = connection.execute(
                    """
                    SELECT *
                    FROM invoices
                    ORDER BY created_at DESC
                    LIMIT ?
                    """,
                    (limit,),
                ).fetchall()
        return [self._row_to_record(row) for row in rows]

    def update(self, record_id: str, invoice_data: dict[str, Any]) -> InvoiceRecord | None:
        record = self.get(record_id)
        if not record:
            return None

        # Update the invoice data while preserving other fields
        updated_invoice = record.invoice.model_copy(update=invoice_data)
        record.invoice = updated_invoice

        with self._connect() as connection:
            connection.execute(
                "UPDATE invoices SET invoice_json = ? WHERE id = ?",
                (record.invoice.model_dump_json(), record_id),
            )
            connection.commit()
        return record

    def get(self, record_id: str) -> InvoiceRecord | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM invoices WHERE id = ?",
                (record_id,),
            ).fetchone()
        if row is None:
            return None
        return self._row_to_record(row)

    def _row_to_record(self, row: sqlite3.Row) -> InvoiceRecord:
        payload: dict[str, Any] = dict(row)
        return InvoiceRecord.model_validate(
            {
                "id": payload["id"],
                "filename": payload["filename"],
                "content_type": payload["content_type"],
                "created_at": datetime.fromisoformat(payload["created_at"]),
                "provider": payload["provider"],
                "stored_name": payload["stored_name"],
                "invoice": json.loads(payload["invoice_json"]),
                "raw_text": payload["raw_text"],
                "warnings": json.loads(payload["warnings_json"]),
            }
        )
