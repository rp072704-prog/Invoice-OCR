from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class LineItem(BaseModel):
    description: str
    quantity: float | None = None
    unit_price: float | None = None
    amount: float | None = None


class InvoiceData(BaseModel):
    vendor_name: str | None = None
    invoice_number: str | None = None
    purchase_order: str | None = None
    invoice_date: str | None = None
    due_date: str | None = None
    currency: str | None = None
    subtotal: float | None = None
    tax: float | None = None
    total: float | None = None
    balance_due: float | None = None
    bill_to: list[str] = Field(default_factory=list)
    line_items: list[LineItem] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


class OCRResult(BaseModel):
    text: str
    source: str
    warnings: list[str] = Field(default_factory=list)


class InvoiceRecord(BaseModel):
    id: str
    filename: str
    content_type: str
    created_at: datetime
    provider: str
    stored_name: str
    invoice: InvoiceData
    raw_text: str
    warnings: list[str] = Field(default_factory=list)


class UploadResponse(BaseModel):
    record: InvoiceRecord
