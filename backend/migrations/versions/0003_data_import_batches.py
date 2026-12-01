"""Add provenance-preserving agricultural dataset staging batches.

Revision ID: 0003_data_import_batches
Revises: 0002_farm_risk
"""
from alembic import op
import sqlalchemy as sa

revision = "0003_data_import_batches"
down_revision = "0002_farm_risk"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "data_import_batches",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("source_title", sa.String(200), nullable=False),
        sa.Column("publisher", sa.String(160), nullable=False),
        sa.Column("source_url", sa.String(500), nullable=False),
        sa.Column("license_terms", sa.Text(), nullable=False),
        sa.Column("reference_period", sa.String(100), nullable=False),
        sa.Column("original_filename", sa.String(255), nullable=False),
        sa.Column("file_format", sa.String(10), nullable=False),
        sa.Column("file_sha256", sa.String(64), nullable=False),
        sa.Column("headers_json", sa.Text(), nullable=False),
        sa.Column("records_json", sa.Text(), nullable=False),
        sa.Column("row_count", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="staged"),
        sa.Column("imported_by_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
    )
    op.create_index("ix_data_import_batches_id", "data_import_batches", ["id"])
    op.create_index("ix_data_import_batches_file_sha256", "data_import_batches", ["file_sha256"])


def downgrade() -> None:
    op.drop_index("ix_data_import_batches_file_sha256", table_name="data_import_batches")
    op.drop_index("ix_data_import_batches_id", table_name="data_import_batches")
    op.drop_table("data_import_batches")
