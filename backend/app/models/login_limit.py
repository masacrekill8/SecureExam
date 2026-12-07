from app.extensions import db


class LoginLimit(db.Model):
    __tablename__ = 'limites_inicio_sesion'

    key = db.Column(db.String(64), primary_key=True)
    window = db.Column(db.BigInteger, nullable=False)
    count = db.Column(db.Integer, nullable=False)
