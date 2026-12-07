"""Añadir contadores compartidos de inicio de sesión."""

import sqlalchemy as sa
from alembic import op

revision = 'cae210e641ab'
down_revision = '1550779e4617'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'limites_inicio_sesion',
        sa.Column('key', sa.String(64), primary_key=True),
        sa.Column('window', sa.BigInteger(), nullable=False),
        sa.Column('count', sa.Integer(), nullable=False),
    )


def downgrade():
    op.drop_table('limites_inicio_sesion')
