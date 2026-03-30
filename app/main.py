from __future__ import annotations

import uuid
from pathlib import Path
from typing import Annotated, Any

from fastapi import Depends, FastAPI, File, HTTPException, Query, Request, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, PlainTextResponse, Response
from fastapi.security import OAuth2PasswordRequestForm
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.config import settings
from app.models import InvoiceRecord, Token, UploadResponse, User, UserCreate, UserInDB
from app.repository import InvoiceRepository
from app.services.auth import (
    create_access_token,
    get_admin_user,
    get_current_user,
    get_password_hash,
    verify_password,
)
from app.services.exporter import InvoiceExporter
from app.services.invoice_parser import InvoiceParser
from app.services.invoice_service import InvoiceService
from app.services.storage import BaseStorage, FileStorage, S3Storage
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

repository = InvoiceRepository(settings.database_path)

if settings.storage_type == "s3":
    if not all([settings.s3_bucket, settings.aws_access_key, settings.aws_secret_key]):
        raise RuntimeError("AWS S3 settings are missing in your environment.")
    storage: BaseStorage = S3Storage(
        bucket_name=settings.s3_bucket,
        region_name=settings.aws_region,
        access_key=settings.aws_access_key,
        secret_key=settings.aws_secret_key,
        max_upload_size_bytes=settings.max_upload_size_bytes,
    )
else:
    storage: BaseStorage = FileStorage(settings.upload_dir, settings.max_upload_size_bytes)
    app.mount("/docs", StaticFiles(directory=str(settings.upload_dir)), name="docs")

extractor = TextExtractor(
    enable_image_ocr=settings.enable_image_ocr,
    tesseract_cmd=settings.tesseract_cmd,
)
parser = InvoiceParser()
service = InvoiceService(repository, storage, extractor, parser)
exporter = InvoiceExporter()


def get_service() -> InvoiceService:
    return service


# --- Authentication Endpoints ---

@app.post("/api/auth/register", response_model=User)
async def register(
    user_data: UserCreate, 
    admin_token: str | None = None,
) -> User:
    is_authorized = (admin_token == settings.admin_token)
    if not is_authorized:
        raise HTTPException(status_code=403, detail="Only admins can register new users.")

    existing = repository.get_user_by_email(user_data.email)
    if existing:
        raise HTTPException(status_code=400, detail="User already exists.")

    new_user = UserInDB(
        id=uuid.uuid4().hex,
        email=user_data.email,
        hashed_password=get_password_hash(user_data.password),
        full_name=user_data.full_name,
        is_admin=True
    )
    repository.save_user(new_user)
    return User(id=new_user.id, email=new_user.email, full_name=new_user.full_name, is_admin=new_user.is_admin)


@app.post("/api/auth/login", response_model=Token)
async def login(form_data: Annotated[OAuth2PasswordRequestForm, Depends()]) -> Token:
    user = repository.get_user_by_email(form_data.username)
    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    access_token = create_access_token(data={"sub": user.id})
    return Token(access_token=access_token, token_type="bearer")


# --- Page Routes ---

@app.get("/", response_class=HTMLResponse)
async def index(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(request=request, name="index.html")


@app.get("/login", response_class=HTMLResponse)
async def login_page(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(request=request, name="login.html")


# --- Protected API Endpoints ---

@app.get("/api/invoices", response_model=list[InvoiceRecord])
async def list_invoices(
    current_user: Annotated[User, Depends(get_current_user)],
    q: str | None = None
) -> list[InvoiceRecord]:
    records = repository.list_recent(user_id=current_user.id, query=q)
    for record in records:
        record.document_url = await storage.get_url(record.stored_name)
    return records


@app.get("/api/invoices/export")
async def export_invoices(
    current_user: Annotated[User, Depends(get_current_user)],
    ids: list[str] = Query(None),
    format: str = Query("csv", regex="^(csv|json)$")
) -> Response:
    # Fetch records. If ids is empty, fetch all (limit 100)
    if ids:
        records = [r for rid in ids if (r := repository.get(rid, user_id=current_user.id))]
    else:
        records = repository.list_recent(user_id=current_user.id, limit=200)

    if not records:
        raise HTTPException(status_code=404, detail="No records found for export.")

    if format == "csv":
        data = exporter.generate_csv_bundle(records)
        return Response(content=data, media_type="text/csv", headers={
            "Content-Disposition": f"attachment; filename=invoices_bundle_{current_user.id[:8]}.csv"
        })
    else:
        data = exporter.generate_json_bundle(records)
        return Response(content=data, media_type="application/json", headers={
            "Content-Disposition": f"attachment; filename=invoices_bundle_{current_user.id[:8]}.json"
        })


@app.get("/api/invoices/{record_id}", response_model=InvoiceRecord)
async def get_invoice(
    record_id: str, 
    current_user: Annotated[User, Depends(get_current_user)]
) -> InvoiceRecord:
    record = repository.get(record_id, user_id=current_user.id)
    if record is None:
        raise HTTPException(status_code=404, detail="Invoice record not found.")
    record.document_url = await storage.get_url(record.stored_name)
    return record


@app.post("/api/invoices/parse", response_model=UploadResponse)
async def parse_invoice(
    current_user: Annotated[User, Depends(get_current_user)],
    file: UploadFile = File(...),
    invoice_service: InvoiceService = Depends(get_service),
) -> UploadResponse:
    try:
        record = await invoice_service.process_upload(file, owner_id=current_user.id)
        record.document_url = await storage.get_url(record.stored_name)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return UploadResponse(record=record)


@app.put("/api/invoices/{record_id}", response_model=InvoiceRecord)
async def update_invoice(
    record_id: str, 
    data: dict[str, Any],
    current_user: Annotated[User, Depends(get_current_user)]
) -> InvoiceRecord:
    updated = repository.update(record_id, user_id=current_user.id, invoice_data=data)
    if updated is None:
        raise HTTPException(status_code=404, detail="Invoice record not found.")
    updated.document_url = await storage.get_url(updated.stored_name)
    return updated
