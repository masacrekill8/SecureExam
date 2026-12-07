"""API administrativa de SecureExam."""
from datetime import datetime, timezone

from flask import Blueprint, current_app, g, jsonify, request
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import AuthSession, Role, User
from app.routes.auth import permission_required
admin_bp = Blueprint("admin", __name__, url_prefix="/api/admin")


def _can_manage_role(role):
    actor_role = g.current_user.role
    if role.name == "administrador" and actor_role.name != "administrador":
        return False
    actor_permissions = {permission.code for permission in actor_role.permissions}
    return all(permission.code in actor_permissions for permission in role.permissions)


def _role_assignment_forbidden():
    return jsonify(error="No tienes permiso para gestionar este rol."), 403


def _user_json(user):
    return {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "role": user.role.name,
        "role_id": user.role_id,
        "is_active": user.is_active,
        "created_at": (
            user.created_at.isoformat()
            if user.created_at else None
        ),
    }


def _active_admin_count():
    return (
        User.query
        .join(Role)
        .filter(
            Role.name == "administrador",
            User.is_active.is_(True)
        )
        .count()
    )


@admin_bp.get("/roles")
@permission_required("roles.read")
def list_roles():
    roles = Role.query.order_by(Role.id.asc()).all()

    return jsonify({
        "roles": [
            {
                "id": role.id,
                "name": role.name,
                "description": role.description,
            }
            for role in roles
        ]
    }), 200
@admin_bp.get("/users")
@permission_required("users.read")
def list_users():
    users = (
        User.query
        .join(Role)
        .order_by(User.id.desc())
        .all()
    )

    return jsonify({
        "users": [_user_json(user) for user in users],
        "total": len(users),
    }), 200
@admin_bp.post("/users")
@permission_required("users.create")
def create_user():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "Se requiere un objeto JSON válido"}), 400

    name = data.get("name")
    email = data.get("email")
    password = data.get("password")
    role_id = data.get("role_id")

    if not all([name, email, password, role_id]):
        return jsonify({
            "error": "Nombre, correo, contraseña y rol son obligatorios"
        }), 400

    if isinstance(role_id, bool):
        return jsonify({"error": "El rol seleccionado no es válido"}), 400

    try:
        role_id = int(role_id)
    except (TypeError, ValueError):
        return jsonify({"error": "El rol seleccionado no es válido"}), 400

    role = db.session.get(Role, role_id)

    if role is None:
        return jsonify({"error": "El rol seleccionado no existe"}), 400

    if not g.current_user.role.has_permission("roles.manage") or not _can_manage_role(role):
        return _role_assignment_forbidden()

    try:
        user = User(name=name, email=email, role=role, is_active=True)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
    except ValueError as exc:
        db.session.rollback()
        return jsonify({"error": str(exc)}), 400
    except IntegrityError:
        db.session.rollback()
        return jsonify({
            "error": "Ya existe una cuenta con ese correo"
        }), 409

    current_app.logger.info('admin.user_created actor_id=%d user_id=%d', g.current_user.id, user.id)
    return jsonify({
        "message": "Usuario creado correctamente",
        "user": _user_json(user),
    }), 201
@admin_bp.patch("/users/<int:user_id>")
@permission_required("users.update")
def update_user(user_id):
    # Serializa los cambios de acceso que podrían dejar al sistema sin administradores.
    db.session.execute(
        select(Role.id).where(Role.name == "administrador").with_for_update()
    ).scalar_one_or_none()
    db.session.refresh(g.current_user)
    if not g.current_user.is_active or not g.current_user.role.has_permission("users.update"):
        return jsonify({"error": "No tienes permiso para realizar esta acción."}), 403

    user = db.session.get(User, user_id, with_for_update=True)

    if user is None:
        return jsonify({"error": "Usuario no encontrado"}), 404

    if not _can_manage_role(user.role):
        return _role_assignment_forbidden()

    data = request.get_json(silent=True)

    if not isinstance(data, dict) or not data:
        return jsonify({"error": "Se requieren datos válidos"}), 400

    new_role = user.role
    new_active = user.is_active

    if "role_id" in data:
        role_id = data["role_id"]

        if isinstance(role_id, bool):
            return jsonify({"error": "El rol seleccionado no es válido"}), 400

        try:
            role_id = int(role_id)
        except (TypeError, ValueError):
            return jsonify({"error": "El rol seleccionado no es válido"}), 400

        new_role = db.session.get(Role, role_id)

        if new_role is None:
            return jsonify({"error": "El rol seleccionado no existe"}), 400

        if new_role.id != user.role_id and (
            not g.current_user.role.has_permission("roles.manage") or not _can_manage_role(new_role)
        ):
            return _role_assignment_forbidden()

    if "is_active" in data:
        if not isinstance(data["is_active"], bool):
            return jsonify({
                "error": "El estado debe ser verdadero o falso"
            }), 400

        new_active = data["is_active"]

    # No permitir que el administrador quite sus propios privilegios.
    if user.id == g.current_user.id:
        if new_role.id != user.role_id or new_active is False:
            return jsonify({
                "error": "No puedes cambiar tu propio rol ni desactivar tu cuenta"
            }), 409

    # Proteger al último administrador activo.
    was_active_admin = (
        user.role.name == "administrador" and user.is_active
    )
    will_remain_active_admin = (
        new_role.name == "administrador" and new_active
    )

    if was_active_admin and not will_remain_active_admin:
        if _active_admin_count() <= 1:
            return jsonify({
                "error": "No puedes quitar el acceso al último administrador activo"
            }), 409

    try:
        if "name" in data:
            user.name = data["name"]

        if "email" in data:
            user.email = data["email"]

        if new_role.id != user.role_id or new_active != user.is_active:
            db.session.execute(
                update(AuthSession)
                .where(AuthSession.user_id == user.id, AuthSession.revoked_at.is_(None))
                .values(revoked_at=datetime.now(timezone.utc))
            )

        user.role = new_role
        user.is_active = new_active

        db.session.commit()

    except ValueError as exc:
        db.session.rollback()
        return jsonify({"error": str(exc)}), 400

    except IntegrityError:
        db.session.rollback()
        return jsonify({
            "error": "El correo ya está registrado"
        }), 409

    current_app.logger.info('admin.user_updated actor_id=%d user_id=%d', g.current_user.id, user.id)
    return jsonify({
        "message": "Usuario actualizado correctamente",
        "user": _user_json(user),
    }), 200
