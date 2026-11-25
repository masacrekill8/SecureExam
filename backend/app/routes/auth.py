from functools import wraps

from flask import (
    Blueprint,
    jsonify,
    request,
    session,
    g
)
from flask_wtf.csrf import generate_csrf
from sqlalchemy import select

from app.extensions import db
from app.models import User


auth_bp = Blueprint(
    "auth",
    __name__,
    url_prefix="/api/auth"
)


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        user_id = session.get("user_id")

        if user_id is None:
            return jsonify({
                "error": "Autenticación requerida."
            }), 401

        user = db.session.get(User, user_id)

        if user is None or not user.is_active:
            session.clear()

            return jsonify({
                "error": "Sesión no válida."
            }), 401

        g.current_user = user

        return view(*args, **kwargs)

    return wrapped


def role_required(*allowed_roles):
    def decorator(view):
        @wraps(view)
        @login_required
        def wrapped(*args, **kwargs):
            if g.current_user.role.name not in allowed_roles:
                return jsonify({
                    "error": "No tienes permisos para acceder."
                }), 403

            return view(*args, **kwargs)

        return wrapped

    return decorator


@auth_bp.get("/csrf")
def get_csrf():
    return jsonify({
        "csrf_token": generate_csrf()
    }), 200


@auth_bp.post("/login")
def login():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "error": "Solicitud inválida."
        }), 400

    email = data.get("email")
    password = data.get("password")

    if not isinstance(email, str) or not isinstance(password, str):
        return jsonify({
            "error": "Correo o contraseña incorrectos."
        }), 401

    email = email.strip().lower()

    if not email or len(email) > 254 or not password or len(password) > 128:
        return jsonify({
            "error": "Correo o contraseña incorrectos."
        }), 401

    user = db.session.execute(
        select(User).where(User.email == email)
    ).scalar_one_or_none()

    if (
        user is None
        or not user.is_active
        or not user.check_password(password)
    ):
        return jsonify({
            "error": "Correo o contraseña incorrectos."
        }), 401

    # Limpiar la sesión anterior antes de autenticar.
    session.clear()

    session["user_id"] = user.id
    session.permanent = True

    return jsonify({
        "message": "Inicio de sesión correcto.",
        "user": {
            "id": user.id,
            "name": user.name,
            "email": user.email,
            "role": user.role.name
        },
        "csrf_token": generate_csrf()
    }), 200


@auth_bp.post("/logout")
@login_required
def logout():
    session.clear()

    return jsonify({
        "message": "Sesión cerrada correctamente."
    }), 200


@auth_bp.get("/me")
@login_required
def me():
    user = g.current_user

    return jsonify({
        "user": {
            "id": user.id,
            "name": user.name,
            "email": user.email,
            "role": user.role.name,
            "is_active": user.is_active
        }
    }), 200
