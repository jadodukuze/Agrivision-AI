import os
import json
import hmac
from pathlib import Path
from uuid import uuid4
from typing import Optional

from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from PIL import Image, UnidentifiedImageError
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from .database import Base, engine, get_db
from .models import User, CropCase, ExpertReview, Farm, FarmObservation, RiskAssessment, RiskAssessmentReview
from .security import create_access_token, decode_access_token, hash_password, verify_password

BASE_DIR = Path(__file__).resolve().parent.parent
UPLOAD_DIR = Path(os.getenv("UPLOAD_DIR", str(BASE_DIR / "storage" / "uploads")))
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
MAX_BYTES = 5 * 1024 * 1024
MAX_IMAGE_PIXELS = 20_000_000
ALLOWED_TYPES = {"image/jpeg": ("JPEG", ".jpg"), "image/png": ("PNG", ".png"), "image/webp": ("WEBP", ".webp")}
RWANDA_ADMIN_DIVISIONS = json.loads((Path(__file__).resolve().parent / "data" / "rwanda_admin_divisions.json").read_text(encoding="utf-8"))
RWANDA_DISTRICT_TO_PROVINCE = {district: province["name"] for province in RWANDA_ADMIN_DIVISIONS["provinces"] for district in province["districts"]}
security = HTTPBearer(auto_error=False)

app = FastAPI(title="AgriVision AI", description="Crop-health case management and expert-review platform. AI diagnosis is not enabled.", version="0.4.0")
origins = [item.strip() for item in os.getenv("CORS_ORIGINS", "http://127.0.0.1:5500,http://localhost:5500").split(",") if item.strip()]
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_credentials=True, allow_methods=["GET", "POST", "PATCH"], allow_headers=["Authorization", "Content-Type"])

@app.on_event("startup")
def create_tables():
    # In production, apply versioned Alembic migrations before starting the API.
    if os.getenv("APP_ENV", "development").lower() == "development":
        Base.metadata.create_all(bind=engine)

class RegisterInput(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: str = Field(min_length=5, max_length=190)
    password: str = Field(min_length=10, max_length=128)
    preferred_language: str = Field(default="en", pattern="^(en|rw)$")

class LoginInput(BaseModel):
    email: str
    password: str

class StaffInput(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: str = Field(min_length=5, max_length=190)
    password: str = Field(min_length=10, max_length=128)
    role: str = Field(pattern="^(expert|admin)$")


class FarmInput(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    province: str = Field(min_length=2, max_length=80)
    district: str = Field(min_length=2, max_length=80)
    sector: Optional[str] = Field(default=None, max_length=80)
    cell: Optional[str] = Field(default=None, max_length=80)
    village: Optional[str] = Field(default=None, max_length=80)
    activity_type: str = Field(pattern="^(crop|livestock|mixed)$")
    production_type: str = Field(min_length=2, max_length=100)
    area_hectares: Optional[float] = Field(default=None, gt=0, le=100000)
    latitude: Optional[float] = Field(default=None, ge=-2.9, le=-1.0)
    longitude: Optional[float] = Field(default=None, ge=28.8, le=30.9)

class FarmObservationInput(BaseModel):
    growth_stage: Optional[str] = Field(default=None, max_length=80)
    rainfall_mm: Optional[float] = Field(default=None, ge=0, le=2000)
    temperature_c: Optional[float] = Field(default=None, ge=-10, le=60)
    humidity_percent: Optional[float] = Field(default=None, ge=0, le=100)
    soil_ph: Optional[float] = Field(default=None, ge=0, le=14)
    soil_moisture_percent: Optional[float] = Field(default=None, ge=0, le=100)
    observed_issue: Optional[str] = Field(default=None, max_length=120)
    notes: Optional[str] = Field(default=None, max_length=3000)

class RiskRequestInput(BaseModel):
    risk_category: str = Field(pattern="^(drought_water_stress|excess_rainfall_flood|pest_disease|soil_condition|production_yield|livestock_health|general)$")

class RiskReviewInput(BaseModel):
    risk_level: str = Field(pattern="^(low|moderate|high|urgent|insufficient_data)$")
    findings: str = Field(min_length=5, max_length=5000)
    recommended_actions: Optional[str] = Field(default=None, max_length=3000)

class BootstrapAdminInput(BaseModel):
    email: str = Field(min_length=5, max_length=190)
    setup_token: str = Field(min_length=32, max_length=256)

class ReviewInput(BaseModel):
    assessment: str = Field(min_length=5, max_length=5000)
    recommended_next_steps: Optional[str] = Field(default=None, max_length=3000)

def user_view(user: User):
    return {"id": user.id, "full_name": user.full_name, "email": user.email, "role": user.role, "preferred_language": user.preferred_language}

def case_view(case: CropCase):
    return {"id": case.id, "farmer_id": case.farmer_id, "farmer_name": case.farmer.full_name, "crop_name": case.crop_name, "location": case.location, "description": case.description, "status": case.status, "created_at": case.created_at.isoformat(), "reviews": [{"assessment": r.assessment, "recommended_next_steps": r.recommended_next_steps, "reviewed_at": r.reviewed_at.isoformat()} for r in case.reviews]}

def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security), db: Session = Depends(get_db)):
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
    return user

def require_roles(*roles):
    def dependency(user: User = Depends(get_current_user)):
        if user.role not in roles:
            raise HTTPException(status_code=403, detail="You do not have permission to perform this action.")
        return user
    return dependency

@app.get("/", tags=["General"])
def root():
    return FileResponse(BASE_DIR.parent / "frontend" / "index.html")

@app.get("/health", tags=["General"])
def health():
    return {"status": "ok"}

@app.post("/api/v1/auth/register", status_code=201, tags=["Authentication"])
def register(data: RegisterInput, db: Session = Depends(get_db)):
    email = data.email.strip().lower()
    if "@" not in email or "." not in email.rsplit("@", 1)[-1]:
        raise HTTPException(status_code=422, detail="Enter a valid email address.")
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=409, detail="An account with this email already exists.")
    user = User(full_name=data.full_name.strip(), email=email, password_hash=hash_password(data.password), role="farmer", preferred_language=data.preferred_language)
    db.add(user); db.commit(); db.refresh(user)
    return user_view(user)

@app.post("/api/v1/auth/login", tags=["Authentication"])
def login(data: LoginInput, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == data.email.strip().lower()).first()
    if user is None or not user.is_active or not verify_password(data.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Incorrect email or password.")
    return {"access_token": create_access_token(user.id, user.role), "token_type": "bearer", "user": user_view(user)}

@app.get("/api/v1/auth/me", tags=["Authentication"])
def me(user: User = Depends(get_current_user)):
    return user_view(user)

@app.post("/api/v1/admin/bootstrap", tags=["Administration"])
def bootstrap_first_admin(data: BootstrapAdminInput, db: Session = Depends(get_db)):
    """Promote the one configured account only once, using a private Render secret."""
    configured_email = os.getenv("ADMIN_BOOTSTRAP_EMAIL", "").strip().lower()
    configured_token = os.getenv("ADMIN_BOOTSTRAP_TOKEN", "")
    if not configured_email or len(configured_token) < 32:
        raise HTTPException(status_code=503, detail="First-admin setup is not enabled.")
    if not hmac.compare_digest(data.setup_token, configured_token):
        raise HTTPException(status_code=403, detail="Invalid setup credentials.")
    if not hmac.compare_digest(data.email.strip().lower(), configured_email):
        raise HTTPException(status_code=403, detail="This account is not authorized for first-admin setup.")

    # Lock the designated account so simultaneous setup requests cannot both pass.
    user = db.query(User).filter(User.email == configured_email).with_for_update().first()
    if user is None:
        raise HTTPException(status_code=404, detail="The configured account must register before setup.")
    if db.query(User).filter(User.role == "admin").first() is not None:
        raise HTTPException(status_code=409, detail="An administrator is already configured.")
    user.role = "admin"
    db.commit()
    db.refresh(user)
    return {"message": "First administrator configured. Remove ADMIN_BOOTSTRAP_TOKEN from Render now, then sign in again.", "user": user_view(user)}

@app.post("/api/v1/admin/users", status_code=201, tags=["Administration"])
def create_staff(data: StaffInput, db: Session = Depends(get_db), admin: User = Depends(require_roles("admin"))):
    email = data.email.strip().lower()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=409, detail="An account with this email already exists.")
    user = User(full_name=data.full_name.strip(), email=email, password_hash=hash_password(data.password), role=data.role)
    db.add(user); db.commit(); db.refresh(user)
    return user_view(user)

@app.get("/api/v1/admin/summary", tags=["Administration"])
def admin_summary(db: Session = Depends(get_db), admin: User = Depends(require_roles("admin"))):
    return {"users": db.query(User).count(), "farmers": db.query(User).filter(User.role == "farmer").count(), "experts": db.query(User).filter(User.role == "expert").count(), "cases": db.query(CropCase).count(), "pending_cases": db.query(CropCase).filter(CropCase.status.in_(["submitted", "under_review"])).count(), "farms": db.query(Farm).count(), "risk_requests": db.query(RiskAssessment).count(), "pending_risk_reviews": db.query(RiskAssessment).filter(RiskAssessment.status == "awaiting_expert_review").count()}

@app.post("/api/v1/cases", status_code=201, tags=["Crop cases"])
async def create_case(crop_name: str = Form(..., min_length=2, max_length=80), location: str = Form("", max_length=120), description: str = Form("", max_length=1000), image: UploadFile = File(...), db: Session = Depends(get_db), farmer: User = Depends(require_roles("farmer"))):
    expected = ALLOWED_TYPES.get(image.content_type or "")
    if expected is None:
        raise HTTPException(status_code=415, detail="Upload a JPG, PNG, or WebP image.")
    content = await image.read(MAX_BYTES + 1)
    if not content or len(content) > MAX_BYTES:
        raise HTTPException(status_code=413, detail="Image must be between 1 byte and 5 MB.")
    try:
        from io import BytesIO
        with Image.open(BytesIO(content)) as picture:
            actual, width, height = picture.format, picture.width, picture.height
            picture.verify()
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        raise HTTPException(status_code=415, detail="The uploaded file is not a valid image.")
    if actual != expected[0]:
        raise HTTPException(status_code=415, detail="The file contents do not match the selected image type.")
    if width < 1 or height < 1 or width * height > MAX_IMAGE_PIXELS:
        raise HTTPException(status_code=413, detail="The image dimensions are not supported.")
    filename = f"{uuid4().hex}{expected[1]}"
    destination = UPLOAD_DIR / filename
    destination.write_bytes(content)
    case = CropCase(farmer_id=farmer.id, crop_name=crop_name.strip(), location=location.strip() or None, description=description.strip() or None, image_path=filename, status="submitted")
    db.add(case); db.commit(); db.refresh(case)
    return {"id": case.id, "status": case.status, "message": "Photo received. It is awaiting expert review; AI diagnosis is not enabled."}

@app.get("/api/v1/cases/mine", tags=["Crop cases"])
def my_cases(db: Session = Depends(get_db), farmer: User = Depends(require_roles("farmer"))):
    cases = db.query(CropCase).filter(CropCase.farmer_id == farmer.id).order_by(CropCase.created_at.desc()).all()
    return [case_view(case) for case in cases]

@app.get("/api/v1/expert/cases", tags=["Expert review"])
def expert_cases(db: Session = Depends(get_db), expert: User = Depends(require_roles("expert", "admin"))):
    cases = db.query(CropCase).order_by(CropCase.created_at.desc()).all()
    return [case_view(case) for case in cases]

@app.get("/api/v1/expert/cases/{case_id}/image", tags=["Expert review"])
def expert_case_image(
    case_id: int,
    db: Session = Depends(get_db),
    expert: User = Depends(require_roles("expert", "admin")),
):
    """Return a submitted image only to authenticated expert or admin accounts."""
    case = db.query(CropCase).filter(CropCase.id == case_id).first()
    if case is None:
        raise HTTPException(status_code=404, detail="Crop case not found.")

    stored_name = case.image_path
    if not stored_name or Path(stored_name).name != stored_name:
        raise HTTPException(status_code=404, detail="Crop image not found.")

    upload_root = UPLOAD_DIR.resolve()
    image_path = (upload_root / stored_name).resolve()
    if image_path.parent != upload_root or not image_path.is_file():
        raise HTTPException(status_code=404, detail="Crop image not found.")

    media_type = {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".webp": "image/webp",
    }.get(image_path.suffix.lower(), "application/octet-stream")
    return FileResponse(image_path, media_type=media_type, filename=image_path.name)
@app.post("/api/v1/expert/cases/{case_id}/review", tags=["Expert review"])
def review_case(case_id: int, data: ReviewInput, db: Session = Depends(get_db), expert: User = Depends(require_roles("expert", "admin"))):
    case = db.query(CropCase).filter(CropCase.id == case_id).first()
    if case is None:
        raise HTTPException(status_code=404, detail="Crop case not found.")
    review = ExpertReview(case_id=case.id, expert_id=expert.id, assessment=data.assessment.strip(), recommended_next_steps=(data.recommended_next_steps or "").strip() or None)
    case.status = "reviewed"
    db.add(review); db.commit(); db.refresh(case)
    return case_view(case)


FRONTEND_DIR = BASE_DIR.parent / "frontend"
app.mount("/css", StaticFiles(directory=FRONTEND_DIR / "css"), name="frontend-css")
app.mount("/js", StaticFiles(directory=FRONTEND_DIR / "js"), name="frontend-js")


# Nationwide farm and agricultural-risk workflow.
def farm_view(farm: Farm):
    return {
        "id": farm.id, "name": farm.name, "province": farm.province,
        "district": farm.district, "sector": farm.sector, "cell": farm.cell,
        "village": farm.village, "activity_type": farm.activity_type,
        "production_type": farm.production_type, "area_hectares": farm.area_hectares,
        "latitude": farm.latitude, "longitude": farm.longitude,
        "created_at": farm.created_at.isoformat(),
    }

def observation_view(item: FarmObservation):
    return {
        "id": item.id, "farm_id": item.farm_id, "recorded_at": item.recorded_at.isoformat(),
        "growth_stage": item.growth_stage, "rainfall_mm": item.rainfall_mm,
        "temperature_c": item.temperature_c, "humidity_percent": item.humidity_percent,
        "soil_ph": item.soil_ph, "soil_moisture_percent": item.soil_moisture_percent,
        "observed_issue": item.observed_issue, "notes": item.notes, "source": item.source,
    }

def risk_view(item: RiskAssessment):
    return {
        "id": item.id, "farm_id": item.farm_id, "risk_category": item.risk_category,
        "status": item.status, "model_version": item.model_version,
        "model_probability": item.model_probability,
        "geographic_scope": item.geographic_scope, "limitations": item.limitations,
        "created_at": item.created_at.isoformat(),
        "reviews": [{
            "risk_level": review.risk_level, "findings": review.findings,
            "recommended_actions": review.recommended_actions,
            "reviewed_at": review.reviewed_at.isoformat(),
        } for review in item.reviews],
    }

def owned_farm_or_404(db: Session, farm_id: int, farmer_id: int):
    farm = db.query(Farm).filter(Farm.id == farm_id, Farm.farmer_id == farmer_id).first()
    if farm is None:
        raise HTTPException(status_code=404, detail="Farm not found.")
    return farm

@app.get("/api/v1/locations/rwanda", tags=["Reference data"])
def rwanda_locations():
    """Return the verified province and district reference list for Rwanda."""
    return RWANDA_ADMIN_DIVISIONS

@app.post("/api/v1/farms", status_code=201, tags=["Farms"])
def create_farm(data: FarmInput, db: Session = Depends(get_db), farmer: User = Depends(require_roles("farmer"))):
    if (data.latitude is None) != (data.longitude is None):
        raise HTTPException(status_code=422, detail="Provide both latitude and longitude, or leave both empty.")
    province = next((item["name"] for item in RWANDA_ADMIN_DIVISIONS["provinces"] if item["name"].casefold() == data.province.strip().casefold()), None)
    district = next((name for name in RWANDA_DISTRICT_TO_PROVINCE if name.casefold() == data.district.strip().casefold()), None)
    if province is None or district is None or RWANDA_DISTRICT_TO_PROVINCE[district] != province:
        raise HTTPException(status_code=422, detail="Choose a valid Rwanda province and a district belonging to that province.")
    farm = Farm(
        farmer_id=farmer.id, name=data.name.strip(), province=province,
        district=district, sector=(data.sector or "").strip() or None,
        cell=(data.cell or "").strip() or None, village=(data.village or "").strip() or None,
        activity_type=data.activity_type, production_type=data.production_type.strip(),
        area_hectares=data.area_hectares, latitude=data.latitude, longitude=data.longitude,
    )
    db.add(farm); db.commit(); db.refresh(farm)
    return farm_view(farm)

@app.get("/api/v1/farms/mine", tags=["Farms"])
def list_my_farms(db: Session = Depends(get_db), farmer: User = Depends(require_roles("farmer"))):
    farms = db.query(Farm).filter(Farm.farmer_id == farmer.id).order_by(Farm.created_at.desc()).all()
    return [farm_view(farm) for farm in farms]

@app.post("/api/v1/farms/{farm_id}/observations", status_code=201, tags=["Farm observations"])
def add_farm_observation(farm_id: int, data: FarmObservationInput, db: Session = Depends(get_db), farmer: User = Depends(require_roles("farmer"))):
    owned_farm_or_404(db, farm_id, farmer.id)
    item = FarmObservation(farm_id=farm_id, **data.model_dump(exclude_unset=True))
    db.add(item); db.commit(); db.refresh(item)
    return observation_view(item)

@app.get("/api/v1/farms/{farm_id}/observations", tags=["Farm observations"])
def list_farm_observations(farm_id: int, db: Session = Depends(get_db), farmer: User = Depends(require_roles("farmer"))):
    owned_farm_or_404(db, farm_id, farmer.id)
    items = db.query(FarmObservation).filter(FarmObservation.farm_id == farm_id).order_by(FarmObservation.recorded_at.desc()).all()
    return [observation_view(item) for item in items]

@app.post("/api/v1/farms/{farm_id}/risk-assessments", status_code=201, tags=["Agricultural risk"])
def request_risk_assessment(farm_id: int, data: RiskRequestInput, db: Session = Depends(get_db), farmer: User = Depends(require_roles("farmer"))):
    owned_farm_or_404(db, farm_id, farmer.id)
    item = RiskAssessment(
        farm_id=farm_id, requested_by_id=farmer.id, risk_category=data.risk_category,
        status="awaiting_expert_review", model_version=None, model_probability=None,
        geographic_scope="Rwanda-wide coverage is a project goal; predictive coverage is not yet validated.",
        limitations="No validated prediction model is active. This is a request for expert review, not an AI prediction.",
    )
    db.add(item); db.commit(); db.refresh(item)
    return risk_view(item)

@app.get("/api/v1/risk-assessments/mine", tags=["Agricultural risk"])
def list_my_risk_assessments(db: Session = Depends(get_db), farmer: User = Depends(require_roles("farmer"))):
    items = db.query(RiskAssessment).join(Farm).filter(Farm.farmer_id == farmer.id).order_by(RiskAssessment.created_at.desc()).all()
    return [risk_view(item) for item in items]

@app.get("/api/v1/expert/risk-assessments", tags=["Agricultural risk review"])
def expert_risk_queue(db: Session = Depends(get_db), expert: User = Depends(require_roles("expert", "admin"))):
    items = db.query(RiskAssessment).order_by(RiskAssessment.created_at.desc()).all()
    return [risk_view(item) for item in items]

@app.post("/api/v1/expert/risk-assessments/{assessment_id}/review", tags=["Agricultural risk review"])
def review_risk_assessment(assessment_id: int, data: RiskReviewInput, db: Session = Depends(get_db), expert: User = Depends(require_roles("expert", "admin"))):
    item = db.query(RiskAssessment).filter(RiskAssessment.id == assessment_id).first()
    if item is None:
        raise HTTPException(status_code=404, detail="Risk assessment request not found.")
    review = RiskAssessmentReview(
        assessment_id=item.id, expert_id=expert.id, risk_level=data.risk_level,
        findings=data.findings.strip(),
        recommended_actions=(data.recommended_actions or "").strip() or None,
    )
    item.status = "expert_reviewed"
    db.add(review); db.commit(); db.refresh(item)
    return risk_view(item)


# Administrator-only public agricultural dataset staging routes.
from .data_import_routes import router as data_import_router
app.include_router(data_import_router)
