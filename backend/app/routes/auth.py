from functools import wraps
from secrets import token_urlsafe

from flask import (
    Blueprint,
    current_app,
    jsonify,
    request,
    session,
    g
)
from flask_wtf.csrf import generate_csrf
from sqlalchemy import select

from app.extensions import db
from app.login_security import consume_login_attempt
from app.models import User


auth_bp = Blueprint(
    "auth",
    __name__,
    url_prefix="/api/auth"
)
_unavailable_account = User()
_unavailable_account.set_password(token_urlsafe(32))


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
def permission_required(permission_code):
    def decorator(view):
        @wraps(view)
        @login_required
        def wrapped(*args, **kwargs):
            user = g.current_user
            role = user.role

            if role is None or not role.has_permission(permission_code):
                return jsonify({
                    "error": "forbidden",
                    "message": "No tienes permiso para realizar esta acción."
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

    if not email or len(email) > 254 or "\0" in email or not password or len(password) > 128:
        return jsonify({
            "error": "Correo o contraseña incorrectos."
        }), 401

    retry_after = consume_login_attempt(email)
    if retry_after is not None:
        current_app.logger.warning('auth.login_rate_limited')
        return (
            jsonify(error="Demasiados intentos. Intenta de nuevo más tarde."),
            429,
            {'Retry-After': str(retry_after)},
        )

    user = db.session.execute(
        select(User).where(User.email == email)
    ).scalar_one_or_none()

    account = user if user is not None and user.is_active else _unavailable_account
    verified = account.check_password(password)
    if not verified or account is _unavailable_account:
        current_app.logger.info('auth.login_rejected')
        return jsonify({
            "error": "Correo o contraseña incorrectos."
        }), 401

    # Limpiar la sesión anterior antes de autenticar.
    session.clear()

    session["user_id"] = user.id
    session.permanent = True
    current_app.logger.info('auth.login_succeeded user_id=%d', user.id)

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
    current_app.logger.info('auth.logout user_id=%d', g.current_user.id)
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
