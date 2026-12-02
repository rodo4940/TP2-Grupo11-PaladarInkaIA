"""Sesiones revocables y bloqueo transaccional entre cajas."""
from alembic import op
from app.db import LoginSession, OperationLock

revision = "0002"
down_revision = "0001"


def upgrade():
    bind = op.get_bind()
    LoginSession.__table__.create(bind, checkfirst=True)
    OperationLock.__table__.create(bind, checkfirst=True)


def downgrade():
    op.drop_table("login_sessions")
    op.drop_table("operation_locks")
