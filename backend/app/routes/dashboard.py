"""Rutas de paneles SecureExam. Solo renderiza vistas; no crea ni modifica datos."""
from flask import Blueprint, abort, redirect, render_template, session, url_for

from app.models import User
from app.extensions import db
from app.routes.auth import login_required, role_required

dashboard_bp = Blueprint("dashboard", __name__)


def _context(user, role, active_page, breadcrumb, role_home, cta_href=None, cta_label=None):
    full_name = user.name or user.email
    initials = "".join(part[0] for part in full_name.split()[:2]).upper() or "SE"
    labels = {
        "administrador": "Administrador",
        "profesor": "Profesor",
        "estudiante": "Estudiante",
    }
    return {
        "user": {
            "name": full_name,
            "email": user.email,
            "roleLabel": labels.get(role, role.title()),
            "initials": initials,
            "avatar": None,
        },
        "role": role,
        "role_home": role_home,
        "active_page": active_page,
        "breadcrumb_title": breadcrumb,
        "topbar_cta_href": cta_href,
        "topbar_cta_label": cta_label,
    }


def _current_user():
    user_id = session.get("user_id")
    user = db.session.get(User, user_id) if user_id is not None else None
    if user is None or not user.is_active:
        session.clear()
        abort(401)
    return user


@dashboard_bp.get("/panel")
@login_required
def panel_home():
    user = _current_user()
    role = user.role.name
    destinations = {
        "administrador": "dashboard.admin_dashboard",
        "profesor": "dashboard.profesor_dashboard",
        "estudiante": "dashboard.estudiante_dashboard",
    }
    endpoint = destinations.get(role)
    if endpoint is None:
        abort(403)
    return redirect(url_for(endpoint))


@dashboard_bp.get("/admin")
@login_required
@role_required("administrador")
def admin_dashboard():
    user = _current_user()
    return render_template(
        "admin/dashboard.html",
        **_context(user, "administrador", "admin_dashboard", "Resumen general", "/admin")
    )


@dashboard_bp.get("/profesor")
@login_required
@role_required("profesor")
def profesor_dashboard():
    user = _current_user()
    return render_template(
        "profesor/dashboard.html",
        **_context(user, "profesor", "profesor_dashboard", "Panel docente", "/profesor",
                   "/profesor/examenes/nuevo", "Crear examen")
    )


@dashboard_bp.get("/estudiante")
@login_required
@role_required("estudiante")
def estudiante_dashboard():
    user = _current_user()
    return render_template(
        "estudiante/dashboard.html",
        **_context(user, "estudiante", "estudiante_dashboard", "Mi portal académico", "/estudiante")
    )
