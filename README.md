# Invoice OCR Studio — Multi-Tenant Edition

Invoice OCR Studio is a premium, production-ready document processing platform for automated invoice extraction. It transforms the standard upload-and-extract flow into a secure, scalable web product with layout-aware parsing and multi-user isolation.

The app uses spatial-aware OCR to reconstruct complex table layouts from PDFs and images, mapping them into structured data and storing records with full audit trails in a multi-tenant SQLite database.

## 🚀 Key Features

- **Multi-Tenant Security**: Full JWT-based authentication with isolated data ownership.
- **Layout-Aware Extraction**: New spatial-aware engine that reconstructs tables and handles multi-line descriptions.
- **Enterprise Storage**: Modular storage support with **AWS S3** integration and secure presigned URLs.
- **Bulk Export Bundles**: Download your entire history or selected documents as consolidated **CSV** or **JSON** bundles.
- **Interactive Review**: Real-time side-by-side view for document inspection and manual data correction.
- **Premium UI**: Modern, dark-mode glassmorphic interface with micro-animations and scanning effects.

## 🛠️ Stack

- **Backend**: Python 3.11+, FastAPI, JWT, `passlib`
- **Database**: SQLite (SQLAlchemy-ready)
- **Object Storage**: AWS S3 (via `boto3`) or Local Filesystem
- **Extraction**: `pytesseract` (Layout-aware), `pypdf`, `Pillow`
- **UI**: Vanilla JavaScript (ES6+), CSS Grid/Flexbox, Glassmorphism

## 📖 How It Works

1. **Authentication**: Users log in via a secure JWT flow. Registration is restricted to administrators.
2. **Extraction Layer**: 
   - **Images/Scans**: Uses Tesseract `image_to_data` to capture word coordinates.
   - **PDFs**: Reconstructs visual rows by tracking baseline proximity.
3. **Table Reconstruction**: The parser identifies "Anchor Rows" (totals) and buffers multi-line descriptions based on vertical alignment.
4. **Persistence**: Structured data is saved to SQLite, while original documents are securely stored in AWS S3 or the local environment.

## 📂 Project Layout

```text
app/
  main.py           # API Entrypoint
  config.py         # App Configuration
  models.py         # Pydantic & Data Models
  repository.py     # SQLite Persistence & Auth
  services/
    auth.py         # JWT & Password Services
    storage.py      # S3/Local Storage Adapter
    exporter.py     # CSV/JSON Bundling Logic
    text_extractor.py # OCR Engine
    invoice_parser.py # Heuristic Parsing Logic
  static/           # Premium Assets
  templates/        # Jinja2 Layouts
```

## ⚙️ Running Locally

1. Create a virtual environment and install dependencies:
   ```bash
   python -m venv .venv
   source .venv/bin/activate  # or .venv\Scripts\activate
   pip install -e .[dev]
   ```

2. Configure environment variables (optional for local):
   ```bash
   export STORAGE_TYPE=local
   export ADMIN_TOKEN=your-secret-token
   ```

3. Start the developmental server:
   ```bash
   uvicorn app.main:app --reload
   ```

4. **Initial Setup**: Navigate to `/login`, go to the Register tab, and use your `ADMIN_TOKEN` to create the first administrative account.

## 📊 API Endpoints

- `POST /api/auth/login`: Issue access tokens.
- `POST /api/auth/register`: Admin-only user creation.
- `GET /api/invoices`: List user's isolated history.
- `GET /api/invoices/export`: Generate CSV/JSON bundles.
- `POST /api/invoices/parse`: Protected multi-part upload.

## 📝 Roadmap

- [ ] Support vendor-specific parsing profiles
- [ ] Integration with accounting APIs (QuickBooks, Xero)
- [ ] Multi-page document support
- [ ] Webhook notifications for processing completion
