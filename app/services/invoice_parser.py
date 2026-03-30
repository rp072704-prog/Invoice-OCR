from __future__ import annotations

import re
from datetime import datetime
from typing import Iterable

from app.models import InvoiceData, LineItem, OCRResult, VisualBlock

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
    def parse(self, result: OCRResult) -> InvoiceData:
        raw_text = result.text
        lines = [line.strip() for line in raw_text.splitlines()]
        compact_lines = [line for line in lines if line]

        visual_lines = self._reconstruct_lines(result.blocks) if result.blocks else compact_lines

        invoice = InvoiceData()
        invoice.vendor_name = self._extract_vendor_name(visual_lines or compact_lines)
        invoice.invoice_number = self._extract_first_match(INVOICE_NUMBER_PATTERNS, raw_text)
        invoice.purchase_order = self._extract_first_match(PURCHASE_ORDER_PATTERNS, raw_text)
        invoice.invoice_date = self._extract_named_date(INVOICE_DATE_PATTERN, raw_text)
        invoice.due_date = self._extract_named_date(DUE_DATE_PATTERN, raw_text)
        invoice.currency = self._extract_currency(raw_text)
        invoice.bill_to = self._extract_bill_to(lines)
        invoice.line_items = self._extract_line_items_spatial(result.blocks) if result.blocks else self._extract_line_items(compact_lines)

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

    def _reconstruct_lines(self, blocks: list[VisualBlock]) -> list[str]:
        if not blocks:
            return []
        # Sort by y, then x
        sorted_blocks = sorted(blocks, key=lambda b: (b.y, b.x))
        lines: list[list[VisualBlock]] = []
        if sorted_blocks:
            current_line = [sorted_blocks[0]]
            for i in range(1, len(sorted_blocks)):
                prev = sorted_blocks[i - 1]
                curr = sorted_blocks[i]
                # If within 10px vertically, consider same line
                if abs(curr.y - prev.y) < 10:
                    current_line.append(curr)
                else:
                    lines.append(current_line)
                    current_line = [curr]
            lines.append(current_line)

        return [" ".join(b.text for b in sorted(line, key=lambda b: b.x)) for line in lines]

    def _extract_line_items_spatial(self, blocks: list[VisualBlock]) -> list[LineItem]:
        # Group into visual lines
        sorted_blocks = sorted(blocks, key=lambda b: (b.y, b.x))
        rows: list[list[VisualBlock]] = []
        if not sorted_blocks:
            return []
        
        current_row = [sorted_blocks[0]]
        for i in range(1, len(sorted_blocks)):
            if abs(sorted_blocks[i].y - sorted_blocks[i-1].y) < 10:
                current_row.append(sorted_blocks[i])
            else:
                rows.append(current_row)
                current_row = [sorted_blocks[i]]
        rows.append(current_row)

        items: list[LineItem] = []
        pending_description: list[str] = []

        for row in rows:
            line_text = " ".join(b.text for b in sorted(row, key=lambda b: b.x))
            
            # Skip totals/headers
            if re.search(r"(subtotal|total|tax|balance due|invoice date|due date|page)", line_text, re.IGNORECASE):
                continue

            # Look for an amount at the end of the row
            # Filter blocks that look like numbers/amounts
            row_sorted = sorted(row, key=lambda b: b.x)
            last_block = row_sorted[-1]
            amount = self._to_amount(last_block.text)

            if amount is not None and amount > 0:
                # This is likely an anchor row
                # Extract description from preceding blocks
                desc_parts = [b.text for b in row_sorted[:-1]]
                if pending_description:
                    desc_parts = pending_description + desc_parts
                    pending_description = []
                
                description = " ".join(desc_parts).strip()
                
                # Heuristic: if penultimate block is a number, call it unit price or quantity
                quantity = None
                unit_price = None
                if len(row_sorted) >= 3:
                    potential_qty = self._to_amount(row_sorted[-2].text)
                    if potential_qty:
                        quantity = potential_qty
                        description = " ".join(p for p in desc_parts[:-1]).strip()

                items.append(LineItem(
                    description=description,
                    quantity=quantity,
                    unit_price=unit_price,
                    amount=amount
                ))
            else:
                # Potential multi-line description continuation
                # Only if the line is relatively short or looks descriptive
                if len(line_text.split()) > 1:
                    pending_description.append(line_text)

        return items[:20]

    def _to_amount(self, value: str | None) -> float | None:
        if value is None:
            return None
        # Remove currency symbols and commas
        cleaned = re.sub(r"[^\d.\-]", "", value)
        if not cleaned or cleaned == ".":
            return None
        try:
            return round(float(cleaned), 2)
        except ValueError:
            return None
