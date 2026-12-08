"""Registrar el motivo de cancelación de intentos."""

import sqlalchemy as sa
from alembic import op

revision = 'ba75f997cc43'
down_revision = '9d13131e866f'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('intentos_examen', sa.Column('cancellation_reason', sa.String(24), nullable=True))


def downgrade():
    op.drop_column('intentos_examen', 'cancellation_reason')
