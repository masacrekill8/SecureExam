import re
from datetime import datetime, timezone

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from sqlalchemy.orm import validates

from app.extensions import db


password_hasher = PasswordHasher()


class User(db.Model):
    __tablename__ = "usuarios"

    id = db.Column(db.Integer, primary_key=True)

    name = db.Column(
        db.String(120),
        nullable=False
    )

    email = db.Column(
        db.String(254),
        unique=True,
        nullable=False,
        index=True
    )

    student_code = db.Column(
        db.String(40),
        unique=True,
        nullable=True,
        index=True
    )

    password_hash = db.Column(
        db.String(255),
        nullable=False
    )

    role_id = db.Column(
        db.Integer,
        db.ForeignKey("roles.id", ondelete="RESTRICT"),
        nullable=False
    )

    is_active = db.Column(
        db.Boolean,
        nullable=False,
        default=True
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc)
    )

    role = db.relationship(
        "Role",
        back_populates="users"
    )

    @validates("name")
    def validate_name(self, key, value):
        if not isinstance(value, str):
            raise ValueError("El nombre debe ser texto")

        value = value.strip()

        if not value or len(value) > 120 or "\0" in value:
            raise ValueError("Nombre inválido")

        return value

    @validates("email")
    def normalize_email(self, key, value):
        if not isinstance(value, str):
            raise ValueError("Correo inválido")

        value = value.strip().lower()

        pattern = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"

        if len(value) > 254 or "\0" in value or not re.fullmatch(pattern, value):
            raise ValueError("Formato de correo inválido")

        return value

    def set_password(self, password):
        if not isinstance(password, str):
            raise ValueError("La contraseña debe ser texto")

        if len(password) < 12:
            raise ValueError(
                "La contraseña debe tener al menos 12 caracteres"
            )

        if len(password) > 128:
            raise ValueError(
                "La contraseña no puede superar 128 caracteres"
            )

        self.password_hash = password_hasher.hash(password)

    def check_password(self, password):
        if not isinstance(password, str):
            return False

        if not self.password_hash:
            return False

        try:
            return password_hasher.verify(
                self.password_hash,
                password
            )
        except (InvalidHashError, VerificationError):
            return False

    def needs_password_rehash(self):
        if not self.password_hash:
            return False

        return password_hasher.check_needs_rehash(
            self.password_hash
        )

    def __repr__(self):
        return f"<User {self.email}>"
