# Invoice OCR Studio — Fullstack Edition

Invoice OCR Studio is a premium, production-ready document processing platform for automated invoice extraction. It features a modern **FastAPI** backend and a high-performance **React + Vite** frontend, providing a seamless end-to-end experience for managing business documents.

The application uses spatial-aware OCR to reconstruct complex table layouts from PDFs and images, mapping them into structured data and storing records with full audit trails in a multi-tenant SQLite database.

## 🚀 Key Features

- **Modern React Dashboard**: Premium, dark-mode glassmorphic interface with real-time updates and micro-animations.
- **Multi-Tenant Security**: Full JWT-based authentication with isolated data ownership.
- **Layout-Aware Extraction**: Advanced OCR engine that reconstructs tables and handles multi-line descriptions.
- **Enterprise Storage**: Modular storage support with **AWS S3** integration or Local Filesystem.
- **Bulk Export Bundles**: Download your entire history or selected documents as consolidated **CSV** or **JSON** bundles.
- **Interactive Review**: Efficiently inspect extracted data alongside original document previews.

## 🛠️ Stack

- **Backend**: Python 3.11+, FastAPI, JWT, SQLAlchemy/SQLModel
- **Frontend**: React 18+, Vite, Lucide Icons, Modern CSS
- **Database**: SQLite (Production-ready abstraction)
- **Object Storage**: AWS S3 (via `boto3`) or Local Filesystem
- **Extraction**: `pytesseract` (Layout-aware), `pypdf`, `Pillow`

## 📂 Project Layout

```text
app/                # FastAPI Backend
  main.py           # API Entrypoint
  models.py         # Pydantic & Data Models
  repository.py     # SQLite Persistence & Auth
  services/         # Business Logic (OCR, Storage, Auth)
frontend/           # React + Vite Frontend
  src/              # Components & Dashboard logic
  public/           # Static Assets
data/               # Local data storage (uploads & database)
tests/              # Backend & Frontend test suites
```

## ⚙️ Running Locally

### 1. Backend Setup (FastAPI)

1. Create a virtual environment and install dependencies:
   ```bash
   python -m venv .venv
   source .venv/bin/activate  # or .venv\Scripts\activate
   pip install -e .
   ```

2. Configure environment variables in `.env` (use `.env.example` as a template).

3. Start the FastAPI server:
   ```bash
   uvicorn app.main:app --reload
   ```

### 2. Frontend Setup (React + Vite)

1. Navigate to the frontend directory:
   ```bash
   cd frontend
   ```

2. Install dependencies:
   ```bash
   npm install
   ```

3. Start the development server:
   ```bash
   npm run dev
   ```

## 📊 API Endpoints

- `POST /api/auth/login`: Issue access tokens.
- `POST /api/auth/register`: Admin-only user creation.
- `GET /api/invoices`: List user's isolated history.
- `GET /api/invoices/{id}`: Get specific invoice details.
- `POST /api/invoices/parse`: Protected multi-part upload for OCR processing.
- `PUT /api/invoices/{id}`: Update extracted invoice data.
- `GET /api/invoices/export`: Generate CSV/JSON bundles.

## 📝 Roadmap

- [ ] Support vendor-specific parsing profiles
- [ ] Integration with accounting APIs (QuickBooks, Xero)
- [ ] Multi-page document support
- [ ] Webhook notifications for processing completion
