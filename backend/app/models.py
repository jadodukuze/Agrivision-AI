from datetime import datetime
from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship
from .database import Base


class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String(120), nullable=False)
    email = Column(String(190), unique=True, index=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(20), nullable=False, default="farmer")
    preferred_language = Column(String(5), nullable=False, default="en")
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    cases = relationship("CropCase", back_populates="farmer")
    farms = relationship("Farm", back_populates="farmer", cascade="all, delete-orphan")


class CropCase(Base):
    __tablename__ = "crop_cases"
    id = Column(Integer, primary_key=True, index=True)
    farmer_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    crop_name = Column(String(80), nullable=False)
    location = Column(String(120), nullable=True)
    description = Column(Text, nullable=True)
    image_path = Column(String(255), nullable=False)
    status = Column(String(30), nullable=False, default="submitted")
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    farmer = relationship("User", back_populates="cases")
    reviews = relationship("ExpertReview", back_populates="case", cascade="all, delete-orphan")


class ExpertReview(Base):
    __tablename__ = "expert_reviews"
    id = Column(Integer, primary_key=True, index=True)
    case_id = Column(Integer, ForeignKey("crop_cases.id"), nullable=False, index=True)
    expert_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    assessment = Column(Text, nullable=False)
    recommended_next_steps = Column(Text, nullable=True)
    reviewed_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    case = relationship("CropCase", back_populates="reviews")


class Farm(Base):
    __tablename__ = "farms"
    id = Column(Integer, primary_key=True, index=True)
    farmer_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(120), nullable=False)
    province = Column(String(80), nullable=False)
    district = Column(String(80), nullable=False, index=True)
    sector = Column(String(80), nullable=True)
    cell = Column(String(80), nullable=True)
    village = Column(String(80), nullable=True)
    activity_type = Column(String(20), nullable=False)
    production_type = Column(String(100), nullable=False)
    area_hectares = Column(Float, nullable=True)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    farmer = relationship("User", back_populates="farms")
    observations = relationship("FarmObservation", back_populates="farm", cascade="all, delete-orphan")
    assessments = relationship("RiskAssessment", back_populates="farm", cascade="all, delete-orphan")


class FarmObservation(Base):
    __tablename__ = "farm_observations"
    id = Column(Integer, primary_key=True, index=True)
    farm_id = Column(Integer, ForeignKey("farms.id", ondelete="CASCADE"), nullable=False, index=True)
    recorded_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    growth_stage = Column(String(80), nullable=True)
    rainfall_mm = Column(Float, nullable=True)
    temperature_c = Column(Float, nullable=True)
    humidity_percent = Column(Float, nullable=True)
    soil_ph = Column(Float, nullable=True)
    soil_moisture_percent = Column(Float, nullable=True)
    observed_issue = Column(String(120), nullable=True)
    notes = Column(Text, nullable=True)
    source = Column(String(40), nullable=False, default="farmer_report")
    farm = relationship("Farm", back_populates="observations")


class RiskAssessment(Base):
    __tablename__ = "risk_assessments"
    id = Column(Integer, primary_key=True, index=True)
    farm_id = Column(Integer, ForeignKey("farms.id", ondelete="CASCADE"), nullable=False, index=True)
    requested_by_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    risk_category = Column(String(60), nullable=False)
    status = Column(String(30), nullable=False, default="awaiting_expert_review")
    model_version = Column(String(80), nullable=True)
    model_probability = Column(Float, nullable=True)
    geographic_scope = Column(String(120), nullable=False, default="Not yet validated")
    limitations = Column(Text, nullable=False, default="No validated prediction model is active. This request requires expert review.")
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    farm = relationship("Farm", back_populates="assessments")
    reviews = relationship("RiskAssessmentReview", back_populates="assessment", cascade="all, delete-orphan")


class RiskAssessmentReview(Base):
    __tablename__ = "risk_assessment_reviews"
    id = Column(Integer, primary_key=True, index=True)
    assessment_id = Column(Integer, ForeignKey("risk_assessments.id", ondelete="CASCADE"), nullable=False, index=True)
    expert_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    risk_level = Column(String(20), nullable=False)
    findings = Column(Text, nullable=False)
    recommended_actions = Column(Text, nullable=True)
    reviewed_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    assessment = relationship("RiskAssessment", back_populates="reviews")



class DataImportBatch(Base):
    """A provenance-preserving staging batch; records are not training data by default."""
    __tablename__ = "data_import_batches"
    id = Column(Integer, primary_key=True, index=True)
    source_title = Column(String(200), nullable=False)
    publisher = Column(String(160), nullable=False)
    source_url = Column(String(500), nullable=False)
    license_terms = Column(Text, nullable=False)
    reference_period = Column(String(100), nullable=False)
    original_filename = Column(String(255), nullable=False)
    file_format = Column(String(10), nullable=False)
    file_sha256 = Column(String(64), nullable=False, index=True)
    headers_json = Column(Text, nullable=False)
    records_json = Column(Text, nullable=False)
    row_count = Column(Integer, nullable=False)
    status = Column(String(20), nullable=False, default="staged")
    imported_by_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
