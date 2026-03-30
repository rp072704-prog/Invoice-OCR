# Invoice OCR Studio

Invoice OCR Studio is a Python-first document processing app for invoice parsing. It takes the kind of upload-and-extract flow that often starts life as an automation workflow and turns it into a standalone web product with its own backend, parser, storage layer, and browser UI.

The app accepts PDFs, images, and plain text files, extracts raw text, maps the text into structured invoice fields, and stores each run in SQLite so previous parses are easy to inspect.

## What is included

- FastAPI backend with upload and retrieval endpoints
- Browser UI for running documents and reviewing saved results
- CLI entrypoint for parsing the same files directly from the terminal
- OCR/text extraction layer with separate handlers for PDFs, images, and TXT files
- Invoice parser for common fields like invoice number, dates, totals, taxes, bill-to details, and line items
- Local SQLite persistence for a simple audit trail
- Parser-focused tests so extraction rules can be tuned safely

## Stack

- Python 3.11+
- FastAPI
- SQLite
- Jinja templates
- Vanilla JavaScript
- `pypdf` for text-based PDFs
- `pytesseract` + Pillow for image OCR

## How it works

1. A document is uploaded through the UI or the API.
2. The file is stored locally with a generated name.
3. The extraction layer decides how to read it:
   - PDF files go through `pypdf`
   - image files go through Tesseract OCR
   - TXT files are read directly
4. The parser applies invoice-specific rules to pull out structured fields.
5. The final record is saved to SQLite and returned to the client.

## Project layout

```text
app/
  main.py
  config.py
  models.py
  repository.py
  services/
    storage.py
    text_extractor.py
    invoice_parser.py
    invoice_service.py
  static/
    styles.css
    app.js
  templates/
    index.html
tests/
  test_invoice_parser.py
```

## Running locally

Create a virtual environment, install dependencies, and start the app:

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -e .[dev]
uvicorn app.main:app --reload
```

Open `http://127.0.0.1:8000` in the browser.

If image OCR is enabled, Tesseract also needs to be installed on the machine. When it is not available, PDF and TXT parsing still work.

## CLI usage

You can run the parser from the terminal without starting the web app:

```bash
invoice-ocr data/sample-invoice.txt
invoice-ocr data/sample-invoice.txt --save
```

## API endpoints

- `GET /` renders the web app
- `GET /health` returns a basic health check
- `GET /api/invoices` lists recent invoice records
- `GET /api/invoices/{record_id}` returns a single saved record
- `POST /api/invoices/parse` accepts a multipart file upload and returns the parsed invoice

Example upload with `curl`:

```bash
curl -X POST "http://127.0.0.1:8000/api/invoices/parse" ^
  -F "file=@sample-invoice.pdf"
```

## Notes on OCR accuracy

The extraction layer is intentionally modular. Text-based PDFs usually parse cleanly with `pypdf`, while scanned invoices depend on image quality and Tesseract accuracy. The parser keeps warnings and notes with each saved record so rough spots are visible instead of being silently ignored.

## Next ideas

- Add table-aware line item extraction for more complex layouts
- Support vendor-specific parsing profiles
- Export parsed invoices as CSV or JSON bundles
- Add authentication and object storage for multi-user deployments
