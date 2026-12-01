"""Add nationwide farm records, observations and expert-reviewed risk requests.

Revision ID: 0002_farm_risk
Revises: 0001_initial
"""
from alembic import op
import sqlalchemy as sa

revision = "0002_farm_risk"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "farms",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("farmer_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("province", sa.String(80), nullable=False),
        sa.Column("district", sa.String(80), nullable=False),
        sa.Column("sector", sa.String(80)),
        sa.Column("cell", sa.String(80)),
        sa.Column("village", sa.String(80)),
        sa.Column("activity_type", sa.String(20), nullable=False),
        sa.Column("production_type", sa.String(100), nullable=False),
        sa.Column("area_hectares", sa.Float),
        sa.Column("latitude", sa.Float),
        sa.Column("longitude", sa.Float),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
    )
    op.create_index("ix_farms_farmer_id", "farms", ["farmer_id"])
    op.create_index("ix_farms_district", "farms", ["district"])
    op.create_index("ix_farms_id", "farms", ["id"])

    op.create_table(
        "farm_observations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("farm_id", sa.Integer(), sa.ForeignKey("farms.id", ondelete="CASCADE"), nullable=False),
        sa.Column("recorded_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("growth_stage", sa.String(80)),
        sa.Column("rainfall_mm", sa.Float),
        sa.Column("temperature_c", sa.Float),
        sa.Column("humidity_percent", sa.Float),
        sa.Column("soil_ph", sa.Float),
        sa.Column("soil_moisture_percent", sa.Float),
        sa.Column("observed_issue", sa.String(120)),
        sa.Column("notes", sa.Text),
        sa.Column("source", sa.String(40), server_default="farmer_report", nullable=False),
    )
    op.create_index("ix_farm_observations_farm_id", "farm_observations", ["farm_id"])
    op.create_index("ix_farm_observations_id", "farm_observations", ["id"])

    op.create_table(
        "risk_assessments",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("farm_id", sa.Integer(), sa.ForeignKey("farms.id", ondelete="CASCADE"), nullable=False),
        sa.Column("requested_by_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("risk_category", sa.String(60), nullable=False),
        sa.Column("status", sa.String(30), server_default="awaiting_expert_review", nullable=False),
        sa.Column("model_version", sa.String(80)),
        sa.Column("model_probability", sa.Float),
        sa.Column("geographic_scope", sa.String(120), server_default="Not yet validated", nullable=False),
        sa.Column("limitations", sa.Text(), server_default="No validated prediction model is active. This request requires expert review.", nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
    )
    op.create_index("ix_risk_assessments_farm_id", "risk_assessments", ["farm_id"])
    op.create_index("ix_risk_assessments_id", "risk_assessments", ["id"])

    op.create_table(
        "risk_assessment_reviews",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("assessment_id", sa.Integer(), sa.ForeignKey("risk_assessments.id", ondelete="CASCADE"), nullable=False),
        sa.Column("expert_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("risk_level", sa.String(20), nullable=False),
        sa.Column("findings", sa.Text(), nullable=False),
        sa.Column("recommended_actions", sa.Text()),
        sa.Column("reviewed_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
    )
    op.create_index("ix_risk_assessment_reviews_assessment_id", "risk_assessment_reviews", ["assessment_id"])
    op.create_index("ix_risk_assessment_reviews_id", "risk_assessment_reviews", ["id"])


def downgrade() -> None:
    op.drop_index("ix_risk_assessment_reviews_id", table_name="risk_assessment_reviews")
    op.drop_index("ix_risk_assessment_reviews_assessment_id", table_name="risk_assessment_reviews")
    op.drop_table("risk_assessment_reviews")
    op.drop_index("ix_risk_assessments_id", table_name="risk_assessments")
    op.drop_index("ix_risk_assessments_farm_id", table_name="risk_assessments")
    op.drop_table("risk_assessments")
    op.drop_index("ix_farm_observations_id", table_name="farm_observations")
    op.drop_index("ix_farm_observations_farm_id", table_name="farm_observations")
    op.drop_table("farm_observations")
    op.drop_index("ix_farms_id", table_name="farms")
    op.drop_index("ix_farms_district", table_name="farms")
    op.drop_index("ix_farms_farmer_id", table_name="farms")
    op.drop_table("farms")
