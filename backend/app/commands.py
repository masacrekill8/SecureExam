import click

from flask.cli import with_appcontext
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import Role, User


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


def register_commands(app):
    app.cli.add_command(seed_roles)
    app.cli.add_command(create_admin)
