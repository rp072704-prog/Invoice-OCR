from __future__ import annotations

from pathlib import Path

from fastapi import Depends, FastAPI, File, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.config import settings
from app.models import InvoiceRecord, UploadResponse
from app.repository import InvoiceRepository
from app.services.invoice_parser import InvoiceParser
from app.services.invoice_service import InvoiceService
from app.services.storage import FileStorage
from app.services.text_extractor import TextExtractor

BASE_DIR = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))

app = FastAPI(title=settings.app_name, version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")
app.mount("/docs", StaticFiles(directory=str(settings.upload_dir)), name="docs")

repository = InvoiceRepository(settings.database_path)
storage = FileStorage(settings.upload_dir, settings.max_upload_size_bytes)
extractor = TextExtractor(
    enable_image_ocr=settings.enable_image_ocr,
    tesseract_cmd=settings.tesseract_cmd,
)
parser = InvoiceParser()
service = InvoiceService(repository, storage, extractor, parser)


def get_service() -> InvoiceService:
    return service


@app.get("/", response_class=HTMLResponse)
async def index(request: Request) -> HTMLResponse:
    recent = repository.list_recent()
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "app_name": settings.app_name,
            "recent_records": recent,
        },
    )


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/invoices", response_model=list[InvoiceRecord])
async def list_invoices(q: str | None = None) -> list[InvoiceRecord]:
    return repository.list_recent(query=q)


@app.get("/api/invoices/{record_id}", response_model=InvoiceRecord)
async def get_invoice(record_id: str) -> InvoiceRecord:
    record = repository.get(record_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Invoice record not found.")
    return record


@app.post("/api/invoices/parse", response_model=UploadResponse)
async def parse_invoice(
    file: UploadFile = File(...),
    invoice_service: InvoiceService = Depends(get_service),
) -> UploadResponse:
    try:
        record = await invoice_service.process_upload(file)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return UploadResponse(record=record)


@app.put("/api/invoices/{record_id}", response_model=InvoiceRecord)
async def update_invoice(record_id: str, data: dict[str, Any]) -> InvoiceRecord:
    updated = repository.update(record_id, data)
    if updated is None:
        raise HTTPException(status_code=404, detail="Invoice record not found.")
    return updated
