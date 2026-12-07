"""Rutas de paneles SecureExam. Solo renderiza vistas; no crea ni modifica datos."""
from flask import Blueprint, abort, g, redirect, render_template, url_for
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.models import Permission, Role
from app.extensions import db
from app.routes.auth import login_required, permission_required, role_required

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


@dashboard_bp.get("/panel")
@login_required
def panel_home():
    user = g.current_user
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
@role_required("administrador")
def admin_dashboard():
    user = g.current_user
    return render_template(
        "admin/dashboard.html",
        **_context(
            user,
            "administrador",
            "admin_dashboard",
            "Resumen general",
            "/admin"
        )
    )


@dashboard_bp.get("/admin/usuarios")
@role_required("administrador")
def admin_users():
    user = g.current_user

    return render_template(
        "admin/users.html",
        **_context(
            user,
            "administrador",
            "admin_users",
            "Gestión de usuarios",
            "/admin"
        )
    )


@dashboard_bp.get("/admin/roles")
@permission_required("roles.read")
def admin_roles():
    user = g.current_user
    if user.role.name != "administrador":
        abort(403)
    roles = db.session.scalars(select(Role).options(selectinload(Role.permissions)).order_by(Role.id)).all()
    permissions = db.session.scalars(select(Permission).order_by(Permission.module, Permission.code)).all()
    return render_template(
        "admin/roles.html",
        roles=roles,
        permissions=permissions,
        assigned={role.id: {permission.id for permission in role.permissions} for role in roles},
        **_context(user, "administrador", "admin_roles", "Roles y permisos", "/admin"),
    )


@dashboard_bp.get("/profesor")
@role_required("profesor")
def profesor_dashboard():
    user = g.current_user
    return render_template(
        "profesor/dashboard.html",
        **_context(user, "profesor", "profesor_dashboard", "Panel docente", "/profesor",
                   "/profesor/examenes/nuevo", "Crear examen")
    )


@dashboard_bp.get("/profesor/grupos")
@permission_required("groups.read")
def profesor_groups():
    user = g.current_user
    role = user.role
    if role.name != "profesor":
        abort(403)
    return render_template(
        "profesor/group_directory.html",
        can_manage=role.has_permission("groups.manage"),
        can_search=role.has_permission("students.read"),
        can_enroll=role.has_permission("students.manage"),
        **_context(user, "profesor", "profesor_groups", "Mis grupos", "/profesor"),
    )


@dashboard_bp.get("/estudiante")
@role_required("estudiante")
def estudiante_dashboard():
    user = g.current_user
    return render_template(
        "estudiante/dashboard.html",
        **_context(user, "estudiante", "estudiante_dashboard", "Mi portal académico", "/estudiante")
    )
