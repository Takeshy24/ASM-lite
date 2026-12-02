"""Create the application tables managed by SQLAlchemy.

The PostgreSQL bootstrap schema remains the source for shared platform tables,
roles, permissions and immutable-audit triggers. This migration supports local
SQLite and clean application deployments without relying on Docker.
"""

from alembic import op
from app.main import Base

revision = "20261104_01"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    Base.metadata.create_all(bind=op.get_bind())


def downgrade() -> None:
    Base.metadata.drop_all(bind=op.get_bind())
