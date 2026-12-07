"""Registrar sesiones revocables de autenticación."""

import sqlalchemy as sa
from alembic import op

revision = '9d13131e866f'
down_revision = 'cae210e641ab'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'sesiones_autenticadas',
        sa.Column('token_hash', sa.String(64), primary_key=True),
        sa.Column('user_id', sa.Integer(), sa.ForeignKey('usuarios.id', ondelete='CASCADE'), nullable=False),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('revoked_at', sa.DateTime(timezone=True)),
    )
    op.create_index('ix_sesiones_autenticadas_user_id', 'sesiones_autenticadas', ['user_id'])


def downgrade():
    op.drop_table('sesiones_autenticadas')
