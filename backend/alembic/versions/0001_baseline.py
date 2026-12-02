"""Línea base: crea el esquema completo desde los modelos (ADR-001). Cambios futuros: `alembic revision --autogenerate`."""
revision = "0001"
down_revision = None
from alembic import op
from app.db import Base
def upgrade(): Base.metadata.create_all(bind=op.get_bind())
def downgrade(): raise RuntimeError("Baseline no reversible: restaure desde backup")
