"""News and service requests."""
from alembic import op

from app.db.models import News, ServiceRequest

revision = "0002_news_requests"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # checkfirst: on a new database the first migration has already created every table
    News.__table__.create(bind=op.get_bind(), checkfirst=True)
    ServiceRequest.__table__.create(bind=op.get_bind(), checkfirst=True)


def downgrade() -> None:
    ServiceRequest.__table__.drop(bind=op.get_bind(), checkfirst=True)
    News.__table__.drop(bind=op.get_bind(), checkfirst=True)
