from __future__ import annotations

import csv
import io
import json
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.models import InvoiceRecord


class InvoiceExporter:
    def generate_json_bundle(self, records: list[InvoiceRecord]) -> str:
        """Returns a single JSON string containing an array of all record data."""
        return json.dumps([r.model_dump(mode="json") for r in records], indent=2)

    def generate_csv_bundle(self, records: list[InvoiceRecord]) -> str:
        """
        Returns a CSV string flattening multiple invoices into a row-per-item format.
        Each row includes invoice-level headers and line-item details.
        """
        output = io.StringIO()
        writer = csv.writer(output)

        # Headers
        headers = [
            "id",
            "filename",
            "provider",
            "created_at",
            "vendor_name",
            "invoice_number",
            "purchase_order",
            "invoice_date",
            "due_date",
            "currency",
            "total",
            "balance_due",
            "item_description",
            "item_quantity",
            "item_unit_price",
            "item_amount",
        ]
        writer.writerow(headers)

        for record in records:
            inv = record.invoice
            base_row = [
                record.id,
                record.filename,
                record.provider,
                record.created_at.isoformat(),
                inv.vendor_name or "",
                inv.invoice_number or "",
                inv.purchase_order or "",
                inv.invoice_date or "",
                inv.due_date or "",
                inv.currency or "",
                inv.total or 0,
                inv.balance_due or 0,
            ]

            if inv.line_items:
                for item in inv.line_items:
                    row = base_row + [
                        item.description or "",
                        item.quantity or 1,
                        item.unit_price or 0,
                        item.amount or 0,
                    ]
                    writer.writerow(row)
            else:
                # Still output the invoice even if no line items were found
                row = base_row + ["(No line items)", "", "", ""]
                writer.writerow(row)

        return output.getvalue()
