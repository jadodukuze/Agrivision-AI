"""Administrator-only endpoints for staging public agricultural datasets."""
import json
from datetime import datetime
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .data_imports import DatasetImportError, MAX_UPLOAD_BYTES, parse_dataset
from .database import get_db
from .models import DataImportBatch, User
from .security import decode_access_token

router = APIRouter(prefix="/api/v1/admin/data-imports", tags=["Agricultural data imports"])
bearer = HTTPBearer(auto_error=False)


def require_import_admin(
    credentials: HTTPAuthorizationCredentials = Depends(bearer),
    db: Session = Depends(get_db),
):
    if credentials is None:
        raise HTTPException(status_code=401, detail="Authentication required.")
    try:
        payload = decode_access_token(credentials.credentials)
        user_id = int(payload.get("sub", ""))
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid or expired access token.")
    user = db.query(User).filter(User.id == user_id, User.is_active.is_(True)).first()
    if user is None:
        raise HTTPException(status_code=401, detail="User account is unavailable.")
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Administrator permission is required.")
    return user


def _metadata(source_title: str, publisher: str, source_url: str, license_terms: str, reference_period: str):
    title = source_title.strip()
    publisher_name = publisher.strip()
    url = source_url.strip()
    parsed = urlparse(url)
    if not title or len(title) > 200:
        raise HTTPException(status_code=422, detail="Provide a dataset title (maximum 200 characters).")
    if not publisher_name or len(publisher_name) > 160:
        raise HTTPException(status_code=422, detail="Provide the publishing institution (maximum 160 characters).")
    if parsed.scheme != "https" or not parsed.netloc:
        raise HTTPException(status_code=422, detail="The source URL must be a valid HTTPS URL.")
    if not license_terms.strip() or len(license_terms) > 1000:
        raise HTTPException(status_code=422, detail="Record the dataset license or reuse conditions (maximum 1,000 characters).")
    if not reference_period.strip() or len(reference_period) > 100:
        raise HTTPException(status_code=422, detail="Provide the dataset reference period or season (maximum 100 characters).")
    return title, publisher_name, url, license_terms.strip(), reference_period.strip()


async def _read_upload(file: UploadFile):
    filename = (file.filename or "").strip()
    if not filename or len(filename) > 255:
        raise HTTPException(status_code=422, detail="Provide a valid CSV or JSON filename.")
    content = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Dataset files must not exceed 5 MB.")
    try:
        return filename, parse_dataset(filename, content)
    except DatasetImportError as exc:
        raise HTTPException(status_code=422, detail=str(exc))


@router.post("/preview")
async def preview_dataset(
    file: UploadFile = File(...),
    source_title: str = Form(...),
    publisher: str = Form(...),
    source_url: str = Form(...),
    license_terms: str = Form(...),
    reference_period: str = Form(...),
    admin: User = Depends(require_import_admin),
):
    _metadata(source_title, publisher, source_url, license_terms, reference_period)
    filename, parsed = await _read_upload(file)
    return {
        "filename": filename,
        "format": parsed["format"],
        "sha256": parsed["sha256"],
        "headers": parsed["headers"],
        "row_count": parsed["row_count"],
        "sample_records": parsed["records"][:5],
        "status": "preview_only",
        "message": "Preview only. No records have been saved.",
    }


@router.post("", status_code=201)
async def stage_dataset(
    file: UploadFile = File(...),
    source_title: str = Form(...),
    publisher: str = Form(...),
    source_url: str = Form(...),
    license_terms: str = Form(...),
    reference_period: str = Form(...),
    db: Session = Depends(get_db),
    admin: User = Depends(require_import_admin),
):
    title, publisher_name, url, terms, period = _metadata(
        source_title, publisher, source_url, license_terms, reference_period
    )
    filename, parsed = await _read_upload(file)
    batch = DataImportBatch(
        source_title=title,
        publisher=publisher_name,
        source_url=url,
        license_terms=terms,
        reference_period=period,
        original_filename=filename,
        file_format=parsed["format"],
        file_sha256=parsed["sha256"],
        headers_json=json.dumps(parsed["headers"], ensure_ascii=False),
        records_json=json.dumps(parsed["records"], ensure_ascii=False, separators=(",", ":")),
        row_count=parsed["row_count"],
        status="staged",
        imported_by_id=admin.id,
    )
    db.add(batch)
    db.commit()
    db.refresh(batch)
    return {
        "id": batch.id,
        "source_title": batch.source_title,
        "publisher": batch.publisher,
        "reference_period": batch.reference_period,
        "row_count": batch.row_count,
        "status": batch.status,
        "sha256": batch.file_sha256,
        "created_at": batch.created_at.isoformat(),
        "message": "Dataset saved to staging. It has not been harmonized or used for model training.",
    }


@router.get("")
def list_import_batches(
    db: Session = Depends(get_db),
    admin: User = Depends(require_import_admin),
):
    batches = db.query(DataImportBatch).order_by(DataImportBatch.created_at.desc()).limit(100).all()
    return [{
        "id": item.id,
        "source_title": item.source_title,
        "publisher": item.publisher,
        "reference_period": item.reference_period,
        "file_format": item.file_format,
        "row_count": item.row_count,
        "status": item.status,
        "created_at": item.created_at.isoformat(),
    } for item in batches]


@router.get("/{batch_id}")
def get_import_batch(
    batch_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_import_admin),
):
    batch = db.query(DataImportBatch).filter(DataImportBatch.id == batch_id).first()
    if batch is None:
        raise HTTPException(status_code=404, detail="Dataset import batch not found.")
    records = json.loads(batch.records_json)
    return {
        "id": batch.id,
        "source_title": batch.source_title,
        "publisher": batch.publisher,
        "source_url": batch.source_url,
        "license_terms": batch.license_terms,
        "reference_period": batch.reference_period,
        "original_filename": batch.original_filename,
        "file_format": batch.file_format,
        "file_sha256": batch.file_sha256,
        "headers": json.loads(batch.headers_json),
        "row_count": batch.row_count,
        "status": batch.status,
        "created_at": batch.created_at.isoformat(),
        "records": records[:100],
        "records_returned": min(len(records), 100),
        "truncated": len(records) > 100,
    }


@router.post("/{batch_id}/harmonize-preview")
def preview_harmonization(
    batch_id: int,
    district_column: str = Form(...),
    crop_column: str = Form(...),
    season_column: str = Form(""),
    area_column: str = Form(""),
    area_unit: str = Form(""),
    rainfall_column: str = Form(""),
    rainfall_unit: str = Form(""),
    temperature_column: str = Form(""),
    temperature_unit: str = Form(""),
    db: Session = Depends(get_db),
    admin: User = Depends(require_import_admin),
):
    """Preview explicitly mapped fields; never updates the staged source batch."""
    from .data_harmonization import harmonize_records

    batch = db.query(DataImportBatch).filter(DataImportBatch.id == batch_id).first()
    if batch is None:
        raise HTTPException(status_code=404, detail="Dataset import batch not found.")
    headers = json.loads(batch.headers_json)
    mapping = {
        "district": district_column.strip(),
        "crop": crop_column.strip(),
        "season": season_column.strip() or None,
        "area": area_column.strip() or None,
        "area_unit": area_unit.strip().lower() or None,
        "rainfall": rainfall_column.strip() or None,
        "rainfall_unit": rainfall_unit.strip().lower() or None,
        "temperature": temperature_column.strip() or None,
        "temperature_unit": temperature_unit.strip().lower() or None,
    }
    for field in ("district", "crop", "season", "area", "rainfall", "temperature"):
        column = mapping.get(field)
        if column and column not in headers:
            raise HTTPException(status_code=422, detail=f"Column '{column}' is not present in this dataset.")
    for dimension in ("area", "rainfall", "temperature"):
        if mapping.get(dimension) and not mapping.get(f"{dimension}_unit"):
            raise HTTPException(status_code=422, detail=f"Select the source unit for {dimension}.")
        if mapping.get(f"{dimension}_unit") and not mapping.get(dimension):
            raise HTTPException(status_code=422, detail=f"Select a source column for {dimension}.")
    try:
        report = harmonize_records(json.loads(batch.records_json), mapping)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    return {
        "batch_id": batch.id,
        "source_title": batch.source_title,
        "source_sha256": batch.file_sha256,
        "column_mapping": mapping,
        **report,
    }
