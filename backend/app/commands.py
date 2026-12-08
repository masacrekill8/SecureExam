from datetime import datetime, timedelta, timezone
from time import sleep

import click

from flask import current_app
from flask.cli import with_appcontext
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.exam_completion import close_expired_batch
from app.models import Exam, ExamAttempt, Permission, Role, User
from app.pilot import seed_pilot


DEFAULT_ROLES = {
    "administrador": "Administración completa del sistema",
    "profesor": "Gestión de exámenes, preguntas y calificaciones",
    "estudiante": "Presentación de exámenes y consulta de resultados",
}


@click.command("seed-roles")
@with_appcontext
def seed_roles():
    """Registra los roles iniciales de SecureExam."""

    created = 0
    existing = 0

    try:
        for name, description in DEFAULT_ROLES.items():
            role = db.session.execute(
                select(Role).where(Role.name == name)
            ).scalar_one_or_none()

            if role is None:
                db.session.add(
                    Role(name=name, description=description)
                )
                created += 1
            else:
                existing += 1

        db.session.commit()

        click.echo("Proceso de roles completado.")
        click.echo(f"Roles creados: {created}")
        click.echo(f"Roles existentes: {existing}")

    except Exception:
        db.session.rollback()
        raise


@click.command("create-admin")
@with_appcontext
def create_admin():
    """Crea una cuenta con el rol de administrador."""

    admin_role = db.session.execute(
        select(Role).where(Role.name == "administrador")
    ).scalar_one_or_none()

    if admin_role is None:
        raise click.ClickException(
            "No existe el rol administrador. Ejecuta primero seed-roles."
        )

    name = click.prompt("Nombre completo")
    email = click.prompt("Correo electrónico")

    user = User()

    try:
        user.name = name
        user.email = email
    except ValueError as error:
        raise click.ClickException(str(error))

    existing_user = db.session.execute(
        select(User).where(User.email == user.email)
    ).scalar_one_or_none()

    if existing_user is not None:
        raise click.ClickException(
            "Ya existe una cuenta registrada con ese correo."
        )

    password = click.prompt(
        "Contraseña",
        hide_input=True,
        confirmation_prompt=True
    )

    try:
        user.set_password(password)
    except ValueError as error:
        raise click.ClickException(str(error))

    user.role = admin_role
    user.is_active = True

    try:
        db.session.add(user)
        db.session.commit()

    except IntegrityError:
        db.session.rollback()
        raise click.ClickException(
            "No se pudo crear la cuenta. Verifica que el correo no esté registrado."
        )

    except Exception:
        db.session.rollback()
        raise

    click.echo("Administrador creado correctamente.")
    click.echo(f"ID: {user.id}")
    click.echo(f"Correo: {user.email}")
    click.echo(f"Rol: {user.role.name}")


@click.command('close-expired-exams')
@click.option('--watch', is_flag=True, help='Sigue cerrando intentos vencidos de forma periódica.')
@click.option('--interval', default=15, type=click.IntRange(1, 300), show_default=True,
              help='Segundos entre comprobaciones en modo continuo.')
@with_appcontext
def close_expired_exams(watch, interval):
    """Entrega los intentos cuyo plazo venció con las respuestas guardadas."""
    while True:
        total = 0
        while processed := close_expired_batch():
            total += processed
        if total:
            current_app.logger.info('exam.expired_closed count=%d', total)
        if not watch:
            click.echo(f'Intentos cerrados: {total}')
            return
        sleep(interval)


@click.command('extend-exam-deadline')
@click.argument('exam_id', type=click.IntRange(min=1))
@click.option('--minutes', required=True, type=click.IntRange(1, 180))
@with_appcontext
def extend_exam_deadline(exam_id, minutes):
    """Amplía los intentos vigentes de un examen durante una incidencia."""
    exam = db.session.scalar(select(Exam).where(Exam.id == exam_id).with_for_update(key_share=True))
    now = datetime.now(timezone.utc)
    if exam is None or exam.status != 'published' or (exam.ends_at and exam.ends_at <= now):
        raise click.ClickException('El examen debe estar publicado y abierto. Los intentos cerrados deben revisarse por separado.')
    if exam.starts_at and exam.starts_at > now:
        raise click.ClickException('El examen aún no está abierto.')
    extension = timedelta(minutes=minutes)
    result = db.session.execute(update(ExamAttempt).where(
        ExamAttempt.exam_id == exam.id, ExamAttempt.status == 'in_progress',
        ExamAttempt.submitted_at.is_(None), ExamAttempt.deadline_at > now,
    ).values(deadline_at=ExamAttempt.deadline_at + extension))
    if exam.ends_at:
        exam.ends_at += extension
    db.session.commit()
    current_app.logger.info('exam.deadline_extended exam_id=%d minutes=%d attempts=%d', exam_id, minutes, result.rowcount)
    click.echo(f'Intentos vigentes ampliados: {result.rowcount}')


def register_commands(app):
    app.cli.add_command(seed_pilot)
    app.cli.add_command(seed_roles)
    app.cli.add_command(create_admin)
    app.cli.add_command(seed_permissions)
    app.cli.add_command(close_expired_exams)
    app.cli.add_command(extend_exam_deadline)

DEFAULT_PERMISSIONS = {
    "users.read": (
        "Consultar usuarios",
        "Consultar las cuentas registradas",
        "usuarios",
    ),
    "users.create": (
        "Crear usuarios",
        "Registrar nuevas cuentas",
        "usuarios",
    ),
    "users.update": (
        "Modificar usuarios",
        "Modificar cuentas y estados",
        "usuarios",
    ),
    "groups.read": (
        "Consultar grupos",
        "Consultar los grupos asignados al profesor",
        "grupos",
    ),
    "groups.manage": (
        "Administrar grupos",
        "Crear, modificar y desactivar grupos",
        "grupos",
    ),
    "students.read": (
        "Consultar estudiantes",
        "Consultar estudiantes disponibles para inscripción",
        "estudiantes",
    ),
    "students.manage": (
        "Administrar estudiantes",
        "Inscribir y retirar estudiantes de grupos",
        "estudiantes",
    ),
    "roles.read": (
        "Consultar roles",
        "Consultar roles y permisos",
        "roles",
    ),
    "roles.manage": (
        "Administrar roles",
        "Gestionar asignaciones de permisos",
        "roles",
    ),
    "exams.read": (
        "Consultar exámenes",
        "Consultar evaluaciones disponibles",
        "examenes",
    ),
    "exams.create": (
        "Crear exámenes",
        "Crear evaluaciones",
        "examenes",
    ),
    "exams.update": (
        "Modificar exámenes",
        "Editar evaluaciones",
        "examenes",
    ),
    "exams.take": (
        "Presentar exámenes",
        "Responder evaluaciones asignadas",
        "examenes",
    ),
    "questions.read": (
        "Consultar preguntas",
        "Consultar el banco de preguntas",
        "preguntas",
    ),
    "questions.manage": (
        "Administrar preguntas",
        "Crear y modificar preguntas",
        "preguntas",
    ),
    "responses.grade": (
        "Calificar respuestas",
        "Evaluar respuestas de estudiantes",
        "calificaciones",
    ),
    "results.read": (
        "Consultar resultados",
        "Consultar resultados según el alcance autorizado",
        "resultados",
    ),
    "settings.manage": (
        "Administrar configuración",
        "Modificar parámetros institucionales",
        "configuracion",
    ),
}


DEFAULT_ROLE_PERMISSIONS = {
    "administrador": set(DEFAULT_PERMISSIONS.keys()),

    "profesor": {
        "exams.read",
        "exams.create",
        "exams.update",
        "questions.read",
        "questions.manage",
        "responses.grade",
        "results.read",
        "groups.read",
        "groups.manage",
        "students.read",
        "students.manage",
    },

    "estudiante": {
        "exams.read",
        "exams.take",
        "results.read",
    },
}


@click.command("seed-permissions")
@with_appcontext
def seed_permissions():
    created = 0
    assigned = 0

    try:
        permissions = {}

        for code, data in DEFAULT_PERMISSIONS.items():
            name, description, module = data

            permission = db.session.execute(
                select(Permission).where(Permission.code == code)
            ).scalar_one_or_none()

            if permission is None:
                permission = Permission(
                    code=code,
                    name=name,
                    description=description,
                    module=module,
                )
                db.session.add(permission)
                created += 1

            permissions[code] = permission

        db.session.flush()

        for role_name, permission_codes in DEFAULT_ROLE_PERMISSIONS.items():
            role = db.session.execute(
                select(Role).where(Role.name == role_name)
            ).scalar_one_or_none()

            if role is None:
                raise click.ClickException(
                    f"No existe el rol requerido: {role_name}"
                )

            current_codes = {p.code for p in role.permissions}

            for code in permission_codes:
                if code not in current_codes:
                    role.permissions.append(permissions[code])
                    assigned += 1

        db.session.commit()

        click.echo("Catálogo de permisos completado.")
        click.echo(f"Permisos creados: {created}")
        click.echo(f"Asignaciones nuevas: {assigned}")

    except Exception:
        db.session.rollback()
        raise
