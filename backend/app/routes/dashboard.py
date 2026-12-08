"""Rutas de paneles SecureExam. Solo renderiza vistas; no crea ni modifica datos."""
from datetime import datetime, timezone

from flask import Blueprint, abort, g, redirect, render_template, request, url_for
from flask_wtf import FlaskForm
from sqlalchemy import func, or_, select
from sqlalchemy.orm import selectinload
from wtforms import IntegerField, StringField, TextAreaField
from wtforms.validators import DataRequired, InputRequired, Length, NumberRange, Optional

from app.models import Exam, ExamAssignment, ExamAttempt, Group, GroupMembership, Permission, Question, Role, User
from app.extensions import db
from app.exam_completion import CANCELLATION_REASONS
from app.routes.auth import login_required, permission_required, role_required

dashboard_bp = Blueprint("dashboard", __name__)


class ExamDraftForm(FlaskForm):
    title = StringField('Título', filters=[lambda value: (value or '').strip()],
                        validators=[DataRequired(), Length(max=180)])
    description = TextAreaField('Descripción', validators=[Optional(), Length(max=4000)])
    duration = IntegerField('Duración en minutos', default=45, validators=[InputRequired(), NumberRange(1, 1440)])


def _student_exams(student_id, now, *, include_closed=False):
    eligible_group = (
        select(GroupMembership.id)
        .join(Group, Group.id == GroupMembership.group_id)
        .where(
            Group.id == ExamAssignment.group_id,
            Group.teacher_id == Exam.teacher_id,
            Group.is_active.is_(True),
            GroupMembership.student_id == student_id,
            GroupMembership.is_active.is_(True),
        )
        .correlate(ExamAssignment, Exam)
        .exists()
    )
    query = select(Exam).where(
        Exam.status == 'published',
        Exam.assignments.any(or_(ExamAssignment.student_id == student_id, eligible_group)),
    )
    if not include_closed:
        query = query.where(or_(Exam.ends_at.is_(None), Exam.ends_at > now))
    return query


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
    metrics = [
        ('Cuentas', db.session.scalar(select(func.count(User.id)))),
        ('Cuentas activas', db.session.scalar(select(func.count(User.id)).where(User.is_active.is_(True)))),
        ('Grupos activos', db.session.scalar(select(func.count(Group.id)).where(Group.is_active.is_(True)))),
        ('Exámenes publicados', db.session.scalar(select(func.count(Exam.id)).where(Exam.status == 'published'))),
    ]
    return render_template(
        "admin/dashboard.html",
        metrics=metrics,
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
    exams = []
    if user.role.has_permission('exams.read'):
        exams = db.session.scalars(
            select(Exam).where(Exam.teacher_id == user.id).order_by(Exam.created_at.desc(), Exam.id.desc()).limit(25)
        ).all()
    return render_template(
        "profesor/dashboard.html",
        exams=exams,
        can_create=user.role.has_permission('exams.create'),
        **_context(user, "profesor", "profesor_dashboard", "Panel docente", "/profesor"),
    )


@dashboard_bp.route('/profesor/examenes/nuevo', methods=['GET', 'POST'])
@permission_required('exams.create')
def profesor_create_exam():
    user = g.current_user
    if user.role.name != 'profesor':
        abort(403)
    form = ExamDraftForm()
    if form.validate_on_submit():
        if any('\0' in value for value in (form.title.data, form.description.data or '')):
            form.title.errors.append('El título y la descripción deben ser texto válido.')
        else:
            exam = Exam(teacher_id=user.id, title=form.title.data,
                        description=form.description.data or None, duration_minutes=form.duration.data)
            db.session.add(exam)
            db.session.commit()
            return redirect(url_for('exams.compose', exam_id=exam.id), code=303)
    return render_template(
        'profesor/exam_draft.html', form=form,
        **_context(user, 'profesor', 'profesor_builder', 'Crear examen', '/profesor'),
    ), 422 if request.method == 'POST' else 200


@dashboard_bp.get('/profesor/banco-preguntas')
@permission_required('questions.read')
def profesor_questions():
    user = g.current_user
    if user.role.name != 'profesor':
        abort(403)
    questions = db.session.scalars(select(Question).where(Question.teacher_id == user.id)
                                   .order_by(Question.created_at.desc(), Question.id.desc()).limit(50)).all()
    return render_template('profesor/questions_list.html', questions=questions,
                           **_context(user, 'profesor', 'profesor_bank', 'Banco de preguntas', '/profesor'))


@dashboard_bp.get('/profesor/revision')
@permission_required('responses.grade')
def profesor_submissions():
    user = g.current_user
    if user.role.name != 'profesor':
        abort(403)
    attempts = db.session.scalars(
        select(ExamAttempt).join(ExamAttempt.exam).options(selectinload(ExamAttempt.exam), selectinload(ExamAttempt.student))
        .where(Exam.teacher_id == user.id, ExamAttempt.submitted_at.is_not(None))
        .order_by(ExamAttempt.submitted_at.desc(), ExamAttempt.id.desc()).limit(50)
    ).all()
    return render_template('profesor/submissions_list.html', attempts=attempts,
                           **_context(user, 'profesor', 'profesor_grading', 'Entregas y notas', '/profesor'))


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
    now = datetime.now(timezone.utc)
    exams = []
    if user.role.has_permission('exams.read'):
        exams = db.session.scalars(_student_exams(user.id, now).order_by(Exam.starts_at.asc().nulls_first(), Exam.id)).all()
    attempts = []
    if user.role.has_permission('exams.take'):
        attempts = db.session.scalars(select(ExamAttempt).options(selectinload(ExamAttempt.exam)).where(
            ExamAttempt.student_id == user.id, ExamAttempt.submitted_at.is_(None),
            ExamAttempt.exam_id.in_(_student_exams(user.id, now, include_closed=True).with_only_columns(Exam.id)),
        ).order_by(ExamAttempt.id.desc())).all()
    return render_template(
        "estudiante/dashboard.html",
        exams=exams,
        attempts=attempts,
        now=now,
        **_context(user, "estudiante", "estudiante_dashboard", "Mi portal académico", "/estudiante")
    )


@dashboard_bp.get('/estudiante/examenes/<int:exam_id>/instrucciones')
@permission_required('exams.read')
def estudiante_exam_instructions(exam_id):
    user = g.current_user
    if user.role.name != 'estudiante':
        abort(403)
    now = datetime.now(timezone.utc)
    exam = db.session.scalar(_student_exams(user.id, now).where(Exam.id == exam_id))
    if exam is None:
        abort(404)
    return render_template('estudiante/exam_details.html', exam=exam,
                           can_start=user.role.has_permission('exams.take') and (exam.starts_at is None or exam.starts_at <= now),
                           **_context(user, 'estudiante', 'estudiante_dashboard', 'Instrucciones', '/estudiante'))


@dashboard_bp.get('/estudiante/historial')
@permission_required('results.read')
def estudiante_history():
    user = g.current_user
    if user.role.name != 'estudiante':
        abort(403)
    attempts = db.session.scalars(
        select(ExamAttempt).options(selectinload(ExamAttempt.exam))
        .where(ExamAttempt.student_id == user.id, ExamAttempt.submitted_at.is_not(None))
        .order_by(ExamAttempt.submitted_at.desc(), ExamAttempt.id.desc()).limit(50)
    ).all()
    return render_template('estudiante/results_list.html', attempts=attempts, cancellation_reasons=CANCELLATION_REASONS,
                           **_context(user, 'estudiante', 'estudiante_history', 'Historial y resultados', '/estudiante'))
