from app.services.invoice_parser import InvoiceParser


SAMPLE_INVOICE = """
Northwind Studio
Invoice # INV-2048
Invoice Date: 12/03/2026
Due Date: 26/03/2026

Bill To
Acme Retail Pvt Ltd
14 Market Road
Bengaluru

Design Retainer        1        1200.00        1200.00
Landing Page Build     1         850.00         850.00
GST: 369.00
Subtotal: 2050.00
Total: 2419.00
"""


def test_parser_extracts_invoice_core_fields() -> None:
    parser = InvoiceParser()

    invoice = parser.parse(SAMPLE_INVOICE)

    assert invoice.vendor_name == "Northwind Studio"
    assert invoice.invoice_number == "INV-2048"
    assert invoice.invoice_date == "2026-03-12"
    assert invoice.due_date == "2026-03-26"
    assert invoice.subtotal == 2050.00
    assert invoice.tax == 369.00
    assert invoice.total == 2419.00
    assert invoice.bill_to == [
        "Acme Retail Pvt Ltd",
        "14 Market Road",
        "Bengaluru",
    ]
    assert len(invoice.line_items) == 2


def test_parser_infers_total_from_line_items_when_total_is_missing() -> None:
    parser = InvoiceParser()
    text = """
    South Store
    Invoice No: SS-88
    March 12 2026
    Support Plan          1        200.00        200.00
    API Integration       1        450.00        450.00
    """

    invoice = parser.parse(text)

    assert invoice.total == 650.00
    assert any("inferred from line items" in note for note in invoice.notes)
