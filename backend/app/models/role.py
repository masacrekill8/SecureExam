from app.extensions import db
from app.models.permission import role_permissions


class Role(db.Model):
    __tablename__ = "roles"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    name = db.Column(
        db.String(30),
        unique=True,
        nullable=False
    )

    description = db.Column(
        db.String(120),
        nullable=True
    )

    users = db.relationship(
        "User",
        back_populates="role"
    )

    permissions = db.relationship(
        "Permission",
        secondary=role_permissions,
        back_populates="roles",
        order_by="Permission.code"
    )

    def has_permission(self, permission_code):
        return any(
            permission.code == permission_code
            for permission in self.permissions
        )

    def __repr__(self):
        return f"<Role {self.name}>"
