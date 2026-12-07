from app.extensions import db


class AuthSession(db.Model):
    __tablename__ = 'sesiones_autenticadas'

    token_hash = db.Column(db.String(64), primary_key=True)
    user_id = db.Column(db.ForeignKey('usuarios.id', ondelete='CASCADE'), nullable=False, index=True)
    expires_at = db.Column(db.DateTime(timezone=True), nullable=False)
    revoked_at = db.Column(db.DateTime(timezone=True))
