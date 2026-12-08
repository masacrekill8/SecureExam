import os
from datetime import datetime, timezone

import click
from flask.cli import with_appcontext
from sqlalchemy import func, select

from app.extensions import db
from app.models import Exam, ExamAssignment, ExamQuestion, Group, GroupMembership, Question, QuestionOption, Role, User
from pilot_credentials import pilot_accounts, pilot_password

PILOT_NAMES = {
    'administrador': 'Andrea Salgado Ríos',
    'profesor01': 'Elena Valdés Moreno',
    'profesor02': 'Javier Medina Solís',
    'profesor03': 'Paula Robles Fuentes',
    'estudiante01': 'Camila Álvarez Vega',
    'estudiante02': 'Mateo Ruiz Cárdenas',
    'estudiante03': 'Lucía Herrera Soto',
    'estudiante04': 'Diego Navarro Cruz',
    'estudiante05': 'Sofía Torres Méndez',
    'estudiante06': 'Emiliano Ortiz Ramos',
    'estudiante07': 'Renata Castillo Flores',
    'estudiante08': 'Leonardo Reyes Luna',
    'estudiante09': 'Valeria Mendoza Paz',
    'estudiante10': 'Gabriel Romero Vidal',
    'estudiante11': 'Mariana Lozano Rojas',
    'estudiante12': 'Nicolás Silva Paredes',
    'estudiante13': 'Elisa Aguilar Mora',
    'estudiante14': 'Daniel Cáceres León',
    'estudiante15': 'Julia Campos Marín',
}

GROUPS = (
    ('PIL-MAT', 'Matemáticas', '¿Cuánto es 3 × 4?', ('7', '12', '14'), 1,
     'Explica cómo verificaste el resultado.'),
    ('PIL-CIE', 'Ciencias', '¿Qué estado del agua corresponde al hielo?', ('Líquido', 'Gaseoso', 'Sólido'), 2,
     'Describe un cambio de estado.'),
    ('PIL-LEC', 'Comprensión lectora', '¿Qué identifica la idea principal?', ('El tema central', 'La primera palabra', 'Un ejemplo'), 0,
     'Explica cómo distingues una idea principal de un ejemplo.'),
)


def _open_item(teacher, prompt, position):
    return ExamQuestion(position=position, points=3, question=Question(
        teacher=teacher, prompt=prompt, question_type='open', points=3,
    ))


@click.command('seed-pilot')
@with_appcontext
def seed_pilot():
    """Carga cuentas ficticias y exámenes en una base de piloto aislada."""
    database = db.engine.url.database or ''
    if os.getenv('SECUREEXAM_PILOT') != 'true' or not database.startswith(('secureexam_pilot', 'secureexam_test_')):
        raise click.ClickException('El piloto requiere una base aislada y SECUREEXAM_PILOT=true.')

    secret = os.getenv('PILOT_ACCOUNT_SECRET', '')
    if len(secret) < 32:
        raise click.ClickException('Configura la clave privada PILOT_ACCOUNT_SECRET.')
    accounts = dict(pilot_accounts())
    db.session.execute(select(func.pg_advisory_xact_lock(7067432)))
    existing = db.session.scalars(select(User).where(User.email.in_(accounts))).all()
    if existing:
        codes = db.session.scalars(select(Group.code).where(Group.code.in_([group[0] for group in GROUPS]))).all()
        if len(existing) == len(accounts) and len(codes) == len(GROUPS):
            changed = 0
            for user in existing:
                label = user.email.split('@')[0]
                default = 'Administrador principal' if label == 'administrador' else label.capitalize()
                if user.name == default and user.role.name == accounts[user.email]:
                    user.name = PILOT_NAMES[label]
                    changed += 1
            db.session.commit()
            click.echo(f'El piloto ya estaba inicializado. Perfiles ficticios actualizados: {changed}.')
            return
        raise click.ClickException('Ya existen cuentas del piloto. Revisa la base antes de continuar.')
    if db.session.scalar(select(func.count(User.id))):
        raise click.ClickException('La primera carga requiere una base sin cuentas.')

    roles = {role.name: role for role in db.session.scalars(select(Role))}
    if not set(accounts.values()).issubset(roles):
        raise click.ClickException('Ejecuta seed-roles y seed-permissions antes de cargar el piloto.')
    users = {}
    for email, role in accounts.items():
        label = email.split('@')[0]
        student_code = f'PIL-{label[-2:]}' if role == 'estudiante' else None
        user = User(email=email, role=roles[role], name=PILOT_NAMES[label], student_code=student_code)
        user.set_password(pilot_password(secret, email))
        users[label] = user
        db.session.add(user)

    now = datetime.now(timezone.utc)
    for index, (code, subject, prompt, options, correct, open_prompt) in enumerate(GROUPS, 1):
        teacher = users[f'profesor{index:02}']
        group = Group(code=code, name=f'Piloto {subject}', subject=subject, teacher=teacher)
        for number in range((index - 1) * 5 + 1, index * 5 + 1):
            group.memberships.append(GroupMembership(student=users[f'estudiante{number:02}']))

        exam = Exam(teacher=teacher, group=group, title=f'{subject} — evaluación piloto', duration_minutes=15,
                    status='published', published_at=now)
        exam.assignments.append(ExamAssignment(group=group))
        objective = Question(teacher=teacher, prompt=prompt, question_type='multiple_choice', points=2)
        objective.options = [QuestionOption(text=option, position=position + 1, is_correct=position == correct)
                             for position, option in enumerate(options)]
        exam.exam_questions.append(ExamQuestion(question=objective, position=1, points=2))
        if index > 1:
            exam.exam_questions.append(_open_item(teacher, open_prompt, 2))
        draft = Exam(teacher=teacher, title=f'{subject} — segundo examen (borrador)', duration_minutes=20)
        draft.exam_questions.append(_open_item(teacher, open_prompt, 1))
        db.session.add_all([group, exam, draft])

    db.session.commit()
    click.echo('Piloto inicializado con 19 cuentas, tres grupos y seis exámenes.')
