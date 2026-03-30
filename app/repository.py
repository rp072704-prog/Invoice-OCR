from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

from app.models import InvoiceRecord, UserInDB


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
            # Users table
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id TEXT PRIMARY KEY,
                    email TEXT UNIQUE NOT NULL,
                    hashed_password TEXT NOT NULL,
                    full_name TEXT,
                    is_admin INTEGER DEFAULT 0
                )
                """
            )
            # Invoices table with owner_id
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS invoices (
                    id TEXT PRIMARY KEY,
                    owner_id TEXT NOT NULL,
                    filename TEXT NOT NULL,
                    content_type TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    provider TEXT NOT NULL,
                    stored_name TEXT NOT NULL,
                    invoice_json TEXT NOT NULL,
                    raw_text TEXT NOT NULL,
                    warnings_json TEXT NOT NULL,
                    FOREIGN KEY (owner_id) REFERENCES users (id)
                )
                """
            )
            connection.commit()

    # User Methods
    def save_user(self, user: UserInDB) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                INSERT OR REPLACE INTO users (id, email, hashed_password, full_name, is_admin)
                VALUES (?, ?, ?, ?, ?)
                """,
                (user.id, user.email, user.hashed_password, user.full_name, 1 if user.is_admin else 0),
            )
            connection.commit()

    def get_user_by_email(self, email: str) -> UserInDB | None:
        with self._connect() as connection:
            row = connection.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        if row:
            return UserInDB(
                id=row["id"],
                email=row["email"],
                hashed_password=row["hashed_password"],
                full_name=row["full_name"],
                is_admin=bool(row["is_admin"]),
            )
        return None

    def get_user(self, user_id: str) -> UserInDB | None:
        with self._connect() as connection:
            row = connection.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        if row:
            return UserInDB(
                id=row["id"],
                email=row["email"],
                hashed_password=row["hashed_password"],
                full_name=row["full_name"],
                is_admin=bool(row["is_admin"]),
            )
        return None

    # Invoice Methods
    def save(self, record: InvoiceRecord) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                INSERT OR REPLACE INTO invoices (
                    id, owner_id, filename, content_type, created_at, provider, 
                    stored_name, invoice_json, raw_text, warnings_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    record.id,
                    record.owner_id,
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

    def list_recent(self, user_id: str, limit: int = 24, query: str | None = None) -> list[InvoiceRecord]:
        with self._connect() as connection:
            if query:
                like_query = f"%{query}%"
                rows = connection.execute(
                    """
                    SELECT * FROM invoices
                    WHERE owner_id = ? AND (filename LIKE ? OR provider LIKE ?)
                    ORDER BY created_at DESC LIMIT ?
                    """,
                    (user_id, like_query, like_query, limit),
                ).fetchall()
            else:
                rows = connection.execute(
                    "SELECT * FROM invoices WHERE owner_id = ? ORDER BY created_at DESC LIMIT ?",
                    (user_id, limit),
                ).fetchall()
        return [self._row_to_record(row) for row in rows]

    def get(self, record_id: str, user_id: str) -> InvoiceRecord | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM invoices WHERE id = ? AND owner_id = ?",
                (record_id, user_id),
            ).fetchone()
        if row:
            return self._row_to_record(row)
        return None

    def update(self, record_id: str, user_id: str, invoice_data: dict[str, Any]) -> InvoiceRecord | None:
        record = self.get(record_id, user_id)
        if not record:
            return None

        updated_invoice = record.invoice.model_copy(update=invoice_data)
        record.invoice = updated_invoice

        with self._connect() as connection:
            connection.execute(
                "UPDATE invoices SET invoice_json = ? WHERE id = ? AND owner_id = ?",
                (record.invoice.model_dump_json(), record_id, user_id),
            )
            connection.commit()
        return record

    def _row_to_record(self, row: sqlite3.Row) -> InvoiceRecord:
        payload = dict(row)
        return InvoiceRecord.model_validate(
            {
                "id": payload["id"],
                "owner_id": payload["owner_id"],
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
