"""Enforce append-only audit on supported database engines."""
from alembic import op
from app.audit_integrity import install_audit_guards

revision = '20261121_02'
down_revision = '20261104_01'
branch_labels = None
depends_on = None


def upgrade():
    install_audit_guards(op.get_bind())


def downgrade():
    # Preserving audit integrity is intentional even when application code rolls back.
    pass
