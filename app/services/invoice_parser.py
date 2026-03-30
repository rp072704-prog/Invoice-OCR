from __future__ import annotations

import re
from datetime import datetime
from typing import Iterable

from app.models import InvoiceData, LineItem

DATE_FORMATS = (
    "%Y-%m-%d",
    "%d-%m-%Y",
    "%d/%m/%Y",
    "%m/%d/%Y",
    "%d.%m.%Y",
    "%d %b %Y",
    "%d %B %Y",
    "%b %d %Y",
    "%B %d %Y",
)

DATE_PATTERN = re.compile(
    r"\b(?:\d{4}-\d{2}-\d{2}|\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4}|[A-Za-z]{3,9}\s+\d{1,2}\s+\d{4})\b"
)
INVOICE_NUMBER_PATTERNS = (
    re.compile(r"invoice\s*(?:number|no|#)?\s*[:\-]?\s*([A-Z0-9\-\/]+)", re.IGNORECASE),
    re.compile(r"inv\s*#\s*([A-Z0-9\-\/]+)", re.IGNORECASE),
)
PURCHASE_ORDER_PATTERNS = (
    re.compile(r"(?:po|purchase order)\s*(?:number|no|#)?\s*[:\-]?\s*([A-Z0-9\-\/]+)", re.IGNORECASE),
)
AMOUNT_LABELS = {
    "subtotal": re.compile(r"(?im)^\s*subtotal\b\s*[:\-]?\s*([$A-Z\s,0-9.]+)\s*$"),
    "tax": re.compile(r"(?im)^\s*(?:tax|vat|gst)\b\s*[:\-]?\s*([$A-Z\s,0-9.]+)\s*$"),
    "total": re.compile(r"(?im)^\s*(?:grand total|invoice total|total amount|total)\b\s*[:\-]?\s*([$A-Z\s,0-9.]+)\s*$"),
    "balance_due": re.compile(r"(?im)^\s*(?:balance due|amount due)\b\s*[:\-]?\s*([$A-Z\s,0-9.]+)\s*$"),
}
INVOICE_DATE_PATTERN = re.compile(r"invoice date\s*[:\-]?\s*(.+)", re.IGNORECASE)
DUE_DATE_PATTERN = re.compile(r"due date\s*[:\-]?\s*(.+)", re.IGNORECASE)
CURRENCY_PATTERN = re.compile(r"(USD|INR|EUR|GBP|\$)")


class InvoiceParser:
    def parse(self, raw_text: str) -> InvoiceData:
        lines = [line.strip() for line in raw_text.splitlines()]
        compact_lines = [line for line in lines if line]

        invoice = InvoiceData()
        invoice.vendor_name = self._extract_vendor_name(compact_lines)
        invoice.invoice_number = self._extract_first_match(INVOICE_NUMBER_PATTERNS, raw_text)
        invoice.purchase_order = self._extract_first_match(PURCHASE_ORDER_PATTERNS, raw_text)
        invoice.invoice_date = self._extract_named_date(INVOICE_DATE_PATTERN, raw_text)
        invoice.due_date = self._extract_named_date(DUE_DATE_PATTERN, raw_text)
        invoice.currency = self._extract_currency(raw_text)
        invoice.bill_to = self._extract_bill_to(lines)
        invoice.line_items = self._extract_line_items(compact_lines)

        for field_name, pattern in AMOUNT_LABELS.items():
            amount = self._extract_amount(raw_text, pattern)
            setattr(invoice, field_name, amount)

        if invoice.total is None and invoice.line_items:
            line_total = sum(item.amount or 0 for item in invoice.line_items)
            if line_total > 0:
                invoice.total = round(line_total, 2)
                invoice.notes.append("Total inferred from line items because no labeled total was found.")

        if invoice.invoice_number is None:
            invoice.notes.append("Invoice number could not be identified from the extracted text.")
        if invoice.invoice_date is None:
            invoice.notes.append("Invoice date could not be identified from the extracted text.")

        return invoice

    def _extract_vendor_name(self, lines: list[str]) -> str | None:
        for line in lines[:6]:
            lowered = line.lower()
            if lowered.startswith(("invoice", "bill to", "ship to", "date", "due")):
                continue
            if re.search(r"\d", line) and len(line.split()) == 1:
                continue
            return line
        return None

    def _extract_first_match(self, patterns: Iterable[re.Pattern[str]], text: str) -> str | None:
        for pattern in patterns:
            match = pattern.search(text)
            if match:
                return match.group(1).strip()
        return None

    def _extract_named_date(self, pattern: re.Pattern[str], text: str) -> str | None:
        match = pattern.search(text)
        if match:
            candidate = self._normalize_date(match.group(1))
            if candidate:
                return candidate
        for token in DATE_PATTERN.findall(text):
            normalized = self._normalize_date(token)
            if normalized:
                return normalized
        return None

    def _normalize_date(self, value: str) -> str | None:
        cleaned = re.sub(r"[^A-Za-z0-9/\-.\s]", " ", value).strip()
        cleaned = re.sub(r"\s+", " ", cleaned)
        for fmt in DATE_FORMATS:
            try:
                return datetime.strptime(cleaned, fmt).date().isoformat()
            except ValueError:
                continue

        if re.match(r"\d{1,2}[/-]\d{1,2}[/-]\d{2}$", cleaned):
            parts = re.split(r"[/-]", cleaned)
            if len(parts[2]) == 2:
                candidate = f"{parts[0]}/{parts[1]}/20{parts[2]}"
                return self._normalize_date(candidate)
        return None

    def _extract_amount(self, text: str, pattern: re.Pattern[str]) -> float | None:
        match = pattern.search(text)
        if not match:
            return None
        return self._to_amount(match.group(1))

    def _extract_currency(self, text: str) -> str | None:
        match = CURRENCY_PATTERN.search(text)
        if not match:
            return None
        token = match.group(1)
        return {"$": "USD"}.get(token, token)

    def _extract_bill_to(self, lines: list[str]) -> list[str]:
        for index, line in enumerate(lines):
            if line.lower().startswith("bill to"):
                block: list[str] = []
                for candidate in lines[index + 1 : index + 6]:
                    if not candidate.strip():
                        if block:
                            break
                        continue
                    if re.match(r"(ship to|invoice|date|due date)", candidate, re.IGNORECASE):
                        break
                    block.append(candidate.strip())
                return block
        return []

    def _extract_line_items(self, lines: list[str]) -> list[LineItem]:
        items: list[LineItem] = []
        for line in lines:
            if re.search(r"(subtotal|total|tax|balance due|invoice date|due date)", line, re.IGNORECASE):
                continue

            amount_match = re.search(r"(\$?\s?\d[\d,]*\.\d{2})\s*$", line)
            if not amount_match:
                continue

            prefix = line[: amount_match.start()].strip(" -\t")
            if len(prefix.split()) < 2:
                continue

            parts = re.split(r"\s{2,}|\t+", prefix)
            description = parts[0].strip()
            quantity = self._to_amount(parts[1]) if len(parts) > 1 else None
            unit_price = self._to_amount(parts[2]) if len(parts) > 2 else None
            amount = self._to_amount(amount_match.group(1))
            items.append(
                LineItem(
                    description=description,
                    quantity=quantity,
                    unit_price=unit_price,
                    amount=amount,
                )
            )

        unique_items: list[LineItem] = []
        seen: set[tuple[str, float | None]] = set()
        for item in items:
            marker = (item.description, item.amount)
            if marker in seen:
                continue
            seen.add(marker)
            unique_items.append(item)
        return unique_items[:12]

    def _to_amount(self, value: str | None) -> float | None:
        if value is None:
            return None
        cleaned = re.sub(r"[^\d.\-]", "", value)
        if not cleaned:
            return None
        try:
            return round(float(cleaned), 2)
        except ValueError:
            return None
