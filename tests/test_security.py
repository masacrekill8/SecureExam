import os
from uuid import uuid4

import pytest
from flask_migrate import upgrade
from sqlalchemy import select
from sqlalchemy.engine import make_url

PASSWORD = "secureexam-test-password"


@pytest.fixture(scope="module")
def app():
    database_url = os.getenv("SECUREEXAM_TEST_DATABASE_URL")
    if not database_url:
        pytest.skip("Se requiere una base PostgreSQL local y aislada")
    url = make_url(database_url)
    host = url.query.get("host", url.host)
    if (
        url.get_backend_name() != "postgresql"
        or not url.database
        or not url.database.startswith("secureexam_test")
        or not isinstance(host, str)
        or not (host in {"localhost", "127.0.0.1", "::1"} or host.startswith("/tmp/"))
        or set(url.query) - {"host", "port"}
    ):
        pytest.fail("Solo se admiten bases secureexam_test* en PostgreSQL local de prueba")

    os.environ.setdefault("SECRET_KEY", uuid4().hex)
    os.environ["DATABASE_URL"] = database_url
    from app import create_app
    from app.traffic import WORKER_LIMITS

    app = create_app({
        "TESTING": True, "SESSION_COOKIE_SECURE": True, "TRUSTED_PROXY_HOPS": 0,
        "WORKER_TRAFFIC_LIMITS": {**WORKER_LIMITS, "login": (100, 200)},
    })
    with app.app_context():
        upgrade(directory=app.extensions["migrate"].directory)
    runner = app.test_cli_runner()
    for command in ("seed-roles", "seed-permissions"):
        result = runner.invoke(args=[command])
        assert result.exit_code == 0, result.output
    return app


@pytest.fixture
def account(app):
    from app.extensions import db
    from app.models import Role, User

    def create(role_name):
        email = f"test-{uuid4().hex}@example.test"
        with app.app_context():
            role = db.session.scalar(select(Role).where(Role.name == role_name))
            user = User(name="Cuenta de prueba", email=email, role=role)
            user.set_password(PASSWORD)
            db.session.add(user)
            db.session.commit()
            return user.id, email

    return create


def csrf(client):
    return client.get("/api/auth/csrf", base_url="https://localhost").json["csrf_token"]


def write(client, path, payload, token, method="POST", **options):
    return client.open(
        path,
        method=method,
        json=payload,
        base_url="https://localhost",
        headers={"X-CSRFToken": token, "Referer": "https://localhost/login"},
        **options,
    )


def login(client, email, **options):
    return write(client, "/api/auth/login", {"email": email, "password": PASSWORD}, csrf(client), **options)


def test_auth_csrf_headers_and_session(app, account):
    _, email = account("estudiante")
    client = app.test_client()
    rejected = write(client, "/api/auth/login", {"email": email, "password": PASSWORD}, "invalid")
    assert rejected.status_code == 400
    assert rejected.json["code"] == "csrf_invalid"
    original = csrf(client)
    result = write(client, "/api/auth/login", {"email": email, "password": PASSWORD}, original)
    assert result.status_code == 200
    assert result.json["csrf_token"] != original
    assert "frame-ancestors 'none'" in result.headers["Content-Security-Policy"]
    assert result.headers["Cache-Control"] == "no-store"
    assert "Strict-Transport-Security" in result.headers
    cookie = result.headers["Set-Cookie"]
    assert all(attribute in cookie for attribute in ("Secure", "HttpOnly", "SameSite=Lax"))
    assert client.get("/api/admin/users", base_url="https://localhost").status_code == 403
    assert write(client, "/api/auth/logout", {}, result.json["csrf_token"]).status_code == 200
    assert client.get("/api/auth/me", base_url="https://localhost").status_code == 401


def test_rate_limit_cannot_be_bypassed_with_new_sessions(app, account, monkeypatch):
    import app.login_security as security

    _, email = account("estudiante")
    monkeypatch.setattr(security, "time", lambda: 1801)
    origin = {"REMOTE_ADDR": "192.0.2.81"}
    for _ in range(8):
        client = app.test_client()
        result = write(
            client, "/api/auth/login", {"email": email, "password": "incorrecta"},
            csrf(client), environ_overrides=origin,
        )
        assert result.status_code == 401

    blocked = login(app.test_client(), email, environ_overrides=origin)
    assert blocked.status_code == 429
    assert blocked.headers["Retry-After"] == "899"
    monkeypatch.setattr(security, "time", lambda: 2700)
    assert login(app.test_client(), email, environ_overrides=origin).status_code == 200


def test_teacher_group_crud_and_isolation(app, account):
    _, owner = account("profesor")
    _, other = account("profesor")
    student_id, student_email = account("estudiante")
    teacher = app.test_client()
    outsider = app.test_client()
    student = app.test_client()
    token = login(teacher, owner).json["csrf_token"]
    other_token = login(outsider, other).json["csrf_token"]
    assert login(student, student_email).status_code == 200
    page = teacher.get('/profesor/grupos', base_url='https://localhost')
    assert page.status_code == 200
    assert b'group_directory.js' in page.data
    assert student.get('/profesor/grupos', base_url='https://localhost').status_code == 403
    assert teacher.get('/api/students', base_url='https://localhost').json['students'] == []
    matches = write(teacher, '/api/students/search', {'q': student_email}, token)
    assert [item['id'] for item in matches.json['students']] == [student_id]

    created = write(teacher, "/api/groups", {"name": "Prueba", "code": uuid4().hex[:20]}, token)
    assert created.status_code == 201
    path = f"/api/groups/{created.json['group']['id']}"
    assert outsider.get(path, base_url="https://localhost").status_code == 404
    assert write(outsider, path, {"name": "Cambio"}, other_token, method="PATCH").status_code == 404
    assert student.get(path, base_url="https://localhost").status_code == 403
    assert write(teacher, path, {"name": "Actualizado"}, token, method="PATCH").status_code == 200
    assert write(teacher, path + "/students", {"student_id": student_id}, token).status_code == 201
    assert teacher.get(path, base_url="https://localhost").json["group"]["students"][0]["id"] == student_id
    assert write(teacher, f"{path}/students/{student_id}", {}, token, method="DELETE").status_code == 200
    assert teacher.get(path, base_url="https://localhost").json["group"]["students"] == []


def test_invalid_admin_inputs_return_client_error(app, account):
    _, admin = account("administrador")
    client = app.test_client()
    token = login(client, admin).json["csrf_token"]
    roles = client.get("/api/admin/roles", base_url="https://localhost").json["roles"]
    result = write(client, "/api/admin/users", {
        "name": ["inválido"], "email": "student@example.test",
        "password": PASSWORD, "role_id": roles[0]["id"],
    }, token)
    assert result.status_code == 400


def test_role_matrix_displays_catalog_only_to_admins(app, account):
    _, admin = account('administrador')
    _, teacher = account('profesor')
    admin_client = app.test_client()
    teacher_client = app.test_client()
    assert login(admin_client, admin).status_code == 200
    assert login(teacher_client, teacher).status_code == 200
    dashboard = admin_client.get('/admin', base_url='https://localhost')
    assert dashboard.status_code == 200
    assert b'Cuentas activas' in dashboard.data
    assert teacher_client.get('/admin', base_url='https://localhost').status_code == 403
    page = admin_client.get('/admin/roles', base_url='https://localhost')
    assert page.status_code == 200
    assert b'groups.manage' in page.data
    assert teacher_client.get('/admin/roles', base_url='https://localhost').status_code == 403


def test_logout_revokes_only_the_current_session(app, account):
    _, email = account('estudiante')
    client = app.test_client()
    second_device = app.test_client()
    signed_in = login(client, email)
    assert login(second_device, email).status_code == 200
    cookie_name = app.config['SESSION_COOKIE_NAME']
    saved = client.get_cookie(cookie_name, domain='localhost')
    assert write(client, '/api/auth/logout', {}, signed_in.json['csrf_token']).status_code == 200
    client.set_cookie(cookie_name, saved.value, domain='localhost', secure=True)
    assert client.get('/api/auth/me', base_url='https://localhost').status_code == 401
    assert second_device.get('/api/auth/me', base_url='https://localhost').status_code == 200


def test_account_reactivation_requires_a_new_session(app, account):
    student_id, email = account('estudiante')
    _, admin_email = account('administrador')
    student = app.test_client()
    admin = app.test_client()
    assert login(student, email).status_code == 200
    token = login(admin, admin_email).json['csrf_token']
    path = f'/api/admin/users/{student_id}'
    for active in (False, True):
        assert write(admin, path, {'is_active': active}, token, method='PATCH').status_code == 200
    assert student.get('/api/auth/me', base_url='https://localhost').status_code == 401
    assert login(student, email).status_code == 200


def test_delegated_user_management_cannot_grant_admin_access(app, account):
    from app.extensions import db
    from app.models import Permission, Role

    role_name = 'delegado_' + uuid4().hex[:12]
    with app.app_context():
        permissions = db.session.scalars(select(Permission).where(Permission.code.in_(
            ['users.create', 'users.update', 'roles.manage', 'exams.take', 'exams.read', 'results.read']
        ))).all()
        db.session.add(Role(name=role_name, permissions=permissions))
        db.session.commit()
        admin_role_id = db.session.scalar(select(Role.id).where(Role.name == 'administrador'))
        student_role_id = db.session.scalar(select(Role.id).where(Role.name == 'estudiante'))

    _, email = account(role_name)
    administrator, _ = account('administrador')
    student, _ = account('estudiante')
    client = app.test_client()
    token = login(client, email).json['csrf_token']
    data = {'name': 'Alta de prueba', 'email': f'{uuid4().hex}@example.test', 'password': PASSWORD}
    assert write(client, '/api/admin/users', {**data, 'role_id': admin_role_id}, token).status_code == 403
    assert write(client, '/api/admin/users', {**data, 'role_id': student_role_id}, token).status_code == 201
    assert write(client, f'/api/admin/users/{student}', {'role_id': admin_role_id}, token, method='PATCH').status_code == 403
    assert write(client, f'/api/admin/users/{administrator}', {'is_active': False}, token, method='PATCH').status_code == 403
    assert write(client, f'/api/admin/users/{student}', {'name': 'Nombre actualizado'}, token, method='PATCH').status_code == 200


def test_teacher_draft_form_persists_and_renders_only_own_exams(app, account):
    from app.extensions import db
    from app.models import Exam

    teacher_id, email = account('profesor')
    _, other_email = account('profesor')
    _, student_email = account('estudiante')
    teacher, outsider, student = (app.test_client() for _ in range(3))
    for client, identity in ((teacher, email), (outsider, other_email), (student, student_email)):
        assert login(client, identity).status_code == 200

    path = '/profesor/examenes/nuevo'
    base = 'https://localhost'
    title = f'Borrador <b>{uuid4().hex}</b>'
    assert student.get(path, base_url=base).status_code == 403
    page = teacher.get(path, base_url=base)
    assert page.status_code == 200
    assert b'name="csrf_token"' in page.data
    payload = {'title': title, 'description': 'Descripción de prueba', 'duration': '0'}
    assert teacher.post(path, data=payload, base_url=base).status_code == 400
    payload['csrf_token'] = csrf(teacher)
    options = {'base_url': base, 'headers': {'Referer': base + path}}
    assert teacher.post(path, data=payload, **options).status_code == 422
    payload['duration'] = '35'
    result = teacher.post(path, data=payload, follow_redirects=True, **options)
    assert result.status_code == 200
    assert result.history[0].status_code == 303
    assert b'&lt;b&gt;' in result.data
    assert title.encode() not in outsider.get('/profesor', base_url=base).data
    with app.app_context():
        exam = db.session.scalar(select(Exam).where(Exam.title == title))
        assert (exam.teacher_id, exam.status, exam.duration_minutes) == (teacher_id, 'draft', 35)
    assert teacher.get('/profesor/banco-preguntas', base_url=base).status_code == 200
    assert teacher.get('/profesor/revision', base_url=base).status_code == 200


def test_student_pages_render_only_owned_results_and_valid_assignments(app, account):
    from datetime import datetime, timedelta, timezone

    from app.extensions import db
    from app.models import Exam, ExamAssignment, ExamAttempt, Group, GroupMembership

    teacher, _ = account('profesor')
    foreign_teacher, _ = account('profesor')
    student, email = account('estudiante')
    outsider, outsider_email = account('estudiante')
    now = datetime.now(timezone.utc)
    titles = {key: f'{key}-{uuid4().hex}' for key in ('direct', 'group', 'foreign', 'expired', 'draft')}
    with app.app_context():
        group = Group(name='Grupo de prueba', code=uuid4().hex[:12], teacher_id=teacher)
        db.session.add(group)
        db.session.flush()
        db.session.add(GroupMembership(group_id=group.id, student_id=student))
        exams = {
            key: Exam(
                title=title, teacher_id=foreign_teacher if key == 'foreign' else teacher,
                status='draft' if key == 'draft' else 'published',
                ends_at=now - timedelta(hours=1) if key == 'expired' else None,
            )
            for key, title in titles.items()
        }
        for key, exam in exams.items():
            target = {'group_id': group.id} if key in {'group', 'foreign'} else {'student_id': student}
            exam.assignments.append(ExamAssignment(**target))
            db.session.add(exam)
        db.session.flush()
        ids = {key: exam.id for key, exam in exams.items()}
        db.session.add(ExamAttempt(
            exam_id=ids['expired'], student_id=student, deadline_at=now, submitted_at=now,
            graded_at=now, total_score=9, feedback='Resultado privado de prueba',
        ))
        db.session.commit()

    client, other = app.test_client(), app.test_client()
    assert login(client, email).status_code == 200
    assert login(other, outsider_email).status_code == 200
    base = 'https://localhost'
    dashboard = client.get('/estudiante', base_url=base)
    assert dashboard.status_code == 200
    for key in ('direct', 'group'):
        assert titles[key].encode() in dashboard.data
        path = f'/estudiante/examenes/{ids[key]}/instrucciones'
        assert client.get(path, base_url=base).status_code == 200
        assert other.get(path, base_url=base).status_code == 404
    for key in ('foreign', 'expired', 'draft'):
        assert titles[key].encode() not in dashboard.data
        assert client.get(f'/estudiante/examenes/{ids[key]}/instrucciones', base_url=base).status_code == 404
    history = client.get('/estudiante/historial', base_url=base)
    assert history.status_code == 200
    assert b'Resultado privado de prueba' in history.data
    assert b'Resultado privado de prueba' not in other.get('/estudiante/historial', base_url=base).data


@pytest.mark.parametrize('with_open', [False, True])
def test_complete_exam_workflow(app, account, monkeypatch, with_open):
    from datetime import datetime, timedelta, timezone

    import app.routes.exams as exam_routes
    from app.extensions import db
    from app.models import Exam, ExamAttempt

    _, teacher_email = account('profesor')
    student_id, student_email = account('estudiante')
    _, outsider_email = account('estudiante')
    teacher, student, outsider = (app.test_client() for _ in range(3))
    teacher_token = login(teacher, teacher_email).json['csrf_token']
    student_token = login(student, student_email).json['csrf_token']
    outsider_token = login(outsider, outsider_email).json['csrf_token']
    base = 'https://localhost'

    def form(client, path, token, values=None):
        return client.post(path, data={**(values or {}), 'csrf_token': token}, base_url=base,
                           headers={'Referer': base + path})

    group = write(teacher, '/api/groups', {'name': 'Grupo examen', 'code': uuid4().hex[:12]}, teacher_token).json['group']
    assert write(teacher, f"/api/groups/{group['id']}/students", {'student_id': student_id}, teacher_token).status_code == 201
    title = 'Evaluación ' + uuid4().hex
    created = form(teacher, '/profesor/examenes/nuevo', teacher_token, {'title': title, 'duration': 5})
    assert created.status_code == 303
    composer = created.location
    exam_id = int(composer.split('/')[-1])
    assert form(teacher, composer + '/preguntas', teacher_token, {
        'prompt': 'Pregunta objetiva', 'kind': 'multiple_choice', 'points': '2',
        'options': 'Incorrecta\nCorrecta', 'correct': '2',
    }).status_code == 303
    if with_open:
        assert form(teacher, composer + '/preguntas', teacher_token, {
            'prompt': 'Explica tu respuesta', 'kind': 'open', 'points': '3',
        }).status_code == 303
    assert form(teacher, composer + '/publicar', teacher_token, {'group_id': group['id']}).status_code == 303
    assert b'Publicado' in teacher.get(composer, base_url=base).data
    assert form(teacher, composer + '/preguntas', teacher_token).status_code == 409

    now = datetime.now(timezone.utc)
    monkeypatch.setattr(exam_routes, '_now', lambda: now)
    start_url = f'/estudiante/examenes/{exam_id}/iniciar'
    assert form(outsider, start_url, outsider_token).status_code == 404
    opened = form(student, start_url, student_token)
    assert opened.status_code == 303
    room_url = opened.location
    assert form(student, start_url, student_token).location == room_url
    assert outsider.get(room_url, base_url=base).status_code == 404
    room = student.get(room_url, base_url=base)
    assert room.status_code == 200
    assert b'Pregunta objetiva' in room.data
    assert b'is_correct' not in room.data
    with app.app_context():
        exam = db.session.get(Exam, exam_id)
        items = exam.exam_questions
        question = items[0].question_id
        correct = items[0].question.options[1].id
        open_question = items[1].question_id if with_open else None

    answer_path = room_url + f'/respuestas/{question}'
    assert write(student, answer_path, {'option_id': 0}, student_token, method='PUT').status_code == 400
    assert write(student, answer_path, {'option_id': correct}, student_token, method='PUT').status_code == 200
    assert b' checked' in student.get(room_url, base_url=base).data
    if with_open:
        assert write(student, room_url + f'/respuestas/{open_question}', {'text': 'Respuesta guardada'},
                     student_token, method='PUT').status_code == 200
        assert b'Respuesta guardada' in student.get(room_url, base_url=base).data

    # Cerrar sesión durante el examen conserva el intento y sus respuestas.
    assert write(student, '/api/auth/logout', {}, student_token).status_code == 200
    assert write(student, answer_path, {'option_id': correct}, student_token, method='PUT').status_code in {400, 401}
    student_token = login(student, student_email).json['csrf_token']
    assert b' checked' in student.get(room_url, base_url=base).data

    monkeypatch.setattr(exam_routes, '_now', lambda: now + timedelta(minutes=5))
    assert write(student, answer_path, {'option_id': correct}, student_token, method='PUT').status_code == 409
    submit_path = room_url + '/entregar'
    assert form(student, submit_path, student_token).status_code == 303
    assert form(student, submit_path, student_token).status_code == 303
    history = student.get('/estudiante/historial', base_url=base)
    assert title.encode() in history.data
    assert title.encode() not in outsider.get('/estudiante/historial', base_url=base).data

    if with_open:
        assert 'Pendiente de calificación'.encode() in history.data
        attempt_id = int(room_url.split('/')[-1])
        grade_path = f'/profesor/entregas/{attempt_id}'
        assert outsider.get(grade_path, base_url=base).status_code == 403
        assert b'Respuesta guardada' in teacher.get(grade_path, base_url=base).data
        with app.app_context():
            attempt = db.session.get(ExamAttempt, attempt_id)
            answer_id = next(answer.id for answer in attempt.responses if answer.question_id == open_question)
        assert form(teacher, grade_path, teacher_token, {f'points_{answer_id}': '9'}).status_code == 303
        assert 'Pendiente de calificación'.encode() in student.get('/estudiante/historial', base_url=base).data
        assert form(teacher, grade_path, teacher_token, {
            f'points_{answer_id}': '2.5', 'feedback': 'Comentario del docente',
        }).status_code == 303
        history = student.get('/estudiante/historial', base_url=base)
        assert b'4.50' in history.data and b'Comentario del docente' in history.data
    else:
        assert b'2.00' in history.data


def test_worker_closes_expired_attempts_and_teacher_tracks_progress(app, account):
    import csv
    from datetime import datetime, timedelta, timezone
    from io import StringIO

    from app.extensions import db
    from app.models import Exam, ExamAssignment, ExamAttempt, ExamQuestion, Group, GroupMembership, Question, QuestionOption
    from app.models import StudentResponse, User

    teacher_id, teacher_email = account('profesor')
    _, other_teacher_email = account('profesor')
    expired_id, expired_email = account('estudiante')
    waiting_id, _ = account('estudiante')
    active_id, _ = account('estudiante')
    now = datetime.now(timezone.utc)
    cutoff = (now - timedelta(minutes=2)).replace(microsecond=0)
    with app.app_context():
        db.session.get(User, expired_id).name = '=1+1'
        group = Group(teacher_id=teacher_id, name='Grupo seguimiento', code=uuid4().hex[:12])
        exam = Exam(title='Examen seguimiento', teacher_id=teacher_id, status='published', ends_at=cutoff)
        live_exam = Exam(title='Examen vigente', teacher_id=teacher_id, status='published')
        db.session.add_all([group, exam, live_exam])
        db.session.flush()
        for user_id in (expired_id, waiting_id):
            db.session.add(GroupMembership(group_id=group.id, student_id=user_id))
        exam.assignments.extend([ExamAssignment(group=group), ExamAssignment(student_id=expired_id)])
        live_exam.assignments.append(ExamAssignment(student_id=active_id))
        question = Question(teacher_id=teacher_id, prompt='Opción correcta', points=2)
        option = QuestionOption(text='Correcta', is_correct=True)
        question.options.append(option)
        exam.exam_questions.append(ExamQuestion(question=question, position=1, points=2))
        expired = ExamAttempt(exam_id=exam.id, student_id=expired_id, started_at=now - timedelta(minutes=4),
                              deadline_at=now + timedelta(minutes=5))
        active = ExamAttempt(exam_id=live_exam.id, student_id=active_id, deadline_at=now + timedelta(minutes=5))
        db.session.add_all([expired, active])
        db.session.flush()
        db.session.add(StudentResponse(attempt_id=expired.id, question_id=question.id,
                                       selected_option_id=option.id, saved_at=cutoff - timedelta(minutes=1)))
        db.session.commit()
        exam_id, expired_attempt_id, active_attempt_id = exam.id, expired.id, active.id
        engine = db.engine

    runner = app.test_cli_runner()
    with engine.begin() as connection:
        connection.execute(select(ExamAttempt.id).where(ExamAttempt.id == expired_attempt_id).with_for_update())
        result = runner.invoke(args=['close-expired-exams'])
        assert result.exit_code == 0, result.output

    with app.app_context():
        assert db.session.get(ExamAttempt, expired_attempt_id).submitted_at is None

    result = runner.invoke(args=['close-expired-exams'])
    assert result.exit_code == 0, result.output
    assert runner.invoke(args=['close-expired-exams']).output.strip() == 'Intentos cerrados: 0'
    with app.app_context():
        expired = db.session.get(ExamAttempt, expired_attempt_id)
        assert expired.submitted_at == cutoff
        assert (expired.status, expired.total_score) == ('graded', 2)
        assert db.session.get(ExamAttempt, active_attempt_id).submitted_at is None

    base = 'https://localhost'
    teacher, outsider, student = (app.test_client() for _ in range(3))
    for client, email in ((teacher, teacher_email), (outsider, other_teacher_email), (student, expired_email)):
        assert login(client, email).status_code == 200
    progress = f'/profesor/examenes/{exam_id}/seguimiento'
    assert outsider.get(progress, base_url=base).status_code == 404
    assert outsider.get(progress + '.csv', base_url=base).status_code == 404
    assert student.get(progress, base_url=base).status_code == 403
    report = teacher.get(progress, base_url=base)
    assert report.status_code == 200
    assert b'Sin iniciar' in report.data and b'Calificado' in report.data
    export = teacher.get(progress + '.csv', base_url=base)
    assert export.status_code == 200
    rows = list(csv.DictReader(StringIO(export.data.decode('utf-8-sig'))))
    assert len(rows) == 2
    grades = {row['Estado']: row for row in rows}
    assert grades['Calificado']['Estudiante'] == "'=1+1"
    assert grades['Calificado']['Puntaje'] == '2.00'
    assert grades['Sin iniciar']['Puntaje'] == ''
    history = student.get('/estudiante/historial', base_url=base)
    assert b'Examen seguimiento' in history.data and b'2.00' in history.data


def test_public_burst_leaves_exam_capacity_available(monkeypatch):
    from flask import Flask
    import app.traffic as traffic

    now = 100
    monkeypatch.setattr(traffic, 'monotonic', lambda: now)
    app = Flask(__name__)
    app.config.update(SECRET_KEY='test-key-only', WORKER_TRAFFIC_LIMITS={**traffic.WORKER_LIMITS, 'public': (1, 2)})
    traffic.install_traffic_guard(app)
    app.add_url_rule('/public', 'public', lambda: ('', 204))
    app.add_url_rule('/save', 'exams.save_answer', lambda: ('', 204), methods=['PUT'])
    app.add_url_rule('/submit', 'exams.submit', lambda: ('', 204), methods=['POST'])
    app.add_url_rule('/health', 'health', lambda: ('', 204))

    client = app.test_client()
    assert [client.get('/public').status_code for _ in range(2)] == [204, 204]
    limited = client.get('/public')
    assert (limited.status_code, limited.headers['Retry-After']) == (429, '1')
    assert client.put('/save').status_code == 429
    assert client.post('/submit').status_code == 429
    signed_in = app.test_client()
    with signed_in.session_transaction() as student:
        student['auth_token'] = 'signed-test-session'
    assert signed_in.put('/save').status_code == 204
    assert signed_in.post('/submit').status_code == 204
    assert client.get('/health').status_code == 204
    now += 1
    assert client.get('/public').status_code == 204


def test_report_budget_is_shared_by_sessions_but_not_by_accounts(app, account, monkeypatch):
    from app.traffic import USER_LIMITS

    _, teacher = account('profesor')
    _, other_teacher = account('profesor')
    primary, second_session, other = (app.test_client() for _ in range(3))
    for client, email in ((primary, teacher), (second_session, teacher), (other, other_teacher)):
        assert login(client, email).status_code == 200
    monkeypatch.setitem(app.config, 'USER_TRAFFIC_LIMITS', {**USER_LIMITS, 'report': (1, 60)})
    base = 'https://localhost'
    assert primary.get('/api/students?q=example', base_url=base).status_code == 200
    limited = second_session.get('/api/students?q=example', base_url=base)
    assert limited.status_code == 429
    assert 1 <= int(limited.headers['Retry-After']) <= 60
    assert other.get('/api/students?q=example', base_url=base).status_code == 200


def test_incident_extension_preserves_closed_attempts(app, account):
    from datetime import datetime, timedelta, timezone
    from app.extensions import db
    from app.models import Exam, ExamAssignment, ExamAttempt

    teacher_id, _ = account('profesor')
    student_id, student_email = account('estudiante')
    finished_student_id, _ = account('estudiante')
    now = datetime.now(timezone.utc)
    old_deadline = now + timedelta(minutes=10)
    with app.app_context():
        exam = Exam(title='Examen incidente', teacher_id=teacher_id, status='published', ends_at=old_deadline)
        exam.assignments.append(ExamAssignment(student_id=student_id))
        db.session.add(exam)
        db.session.flush()
        live = ExamAttempt(exam_id=exam.id, student_id=student_id, deadline_at=old_deadline)
        closed = ExamAttempt(exam_id=exam.id, student_id=finished_student_id, deadline_at=old_deadline,
                             status='graded', submitted_at=now, graded_at=now, total_score=3)
        db.session.add_all([live, closed])
        db.session.commit()
        exam_id, live_id, closed_id = exam.id, live.id, closed.id

    student = app.test_client()
    assert login(student, student_email).status_code == 200
    path = f'/estudiante/intentos/{live_id}/plazo'
    before = student.get(path, base_url='https://localhost').json['remaining_ms']
    result = app.test_cli_runner().invoke(args=['extend-exam-deadline', str(exam_id), '--minutes', '5'])
    assert result.exit_code == 0, result.output
    assert 'Intentos vigentes ampliados: 1' in result.output
    after = student.get(path, base_url='https://localhost').json['remaining_ms']
    assert 299000 < after - before <= 300000
    with app.app_context():
        assert db.session.get(Exam, exam_id).ends_at == old_deadline + timedelta(minutes=5)
        assert db.session.get(ExamAttempt, live_id).deadline_at == old_deadline + timedelta(minutes=5)
        assert db.session.get(ExamAttempt, closed_id).deadline_at == old_deadline
        assert db.session.get(ExamAttempt, closed_id).total_score == 3


@pytest.mark.parametrize('reason', ['tab_hidden', 'pointer_pattern'])
def test_exam_cancellation_is_private_and_terminal(app, account, reason):
    from datetime import datetime, timedelta, timezone
    from app.extensions import db
    from app.models import Exam, ExamAssignment, ExamAttempt, Question, StudentResponse

    teacher_id, teacher_email = account('profesor')
    student_id, student_email = account('estudiante')
    _, outsider_email = account('estudiante')
    with app.app_context():
        exam = Exam(teacher_id=teacher_id, title='Examen con integridad', status='published')
        exam.assignments.append(ExamAssignment(student_id=student_id))
        question = Question(teacher_id=teacher_id, prompt='Pregunta abierta', question_type='open')
        db.session.add_all([exam, question])
        db.session.flush()
        attempt = ExamAttempt(exam_id=exam.id, student_id=student_id,
                              deadline_at=datetime.now(timezone.utc) + timedelta(minutes=5))
        db.session.add(attempt)
        db.session.flush()
        db.session.add(StudentResponse(attempt_id=attempt.id, question_id=question.id, answer_text='Guardado antes del cierre'))
        db.session.commit()
        exam_id, attempt_id, question_id = exam.id, attempt.id, question.id

    teacher, student, outsider = (app.test_client() for _ in range(3))
    teacher_token = login(teacher, teacher_email).json['csrf_token']
    token = login(student, student_email).json['csrf_token']
    outsider_token = login(outsider, outsider_email).json['csrf_token']
    base = 'https://localhost'
    path = f'/estudiante/intentos/{attempt_id}'
    assert write(outsider, path + '/cancelar', {'reason': reason}, outsider_token).status_code == 404
    assert write(student, path + '/cancelar', {'reason': 'otro'}, token).status_code == 400
    assert write(student, path + '/cancelar', {'reason': reason}, token).status_code == 200
    assert write(student, path + '/cancelar', {'reason': 'tab_hidden'}, token).status_code == 200
    assert write(student, path + f'/respuestas/{question_id}', {'text': 'Cambio'}, token, method='PUT').status_code == 409
    assert write(student, path + '/entregar', {}, token).status_code == 303
    assert b'Cancelado' in student.get('/estudiante/historial', base_url=base).data
    assert b'Cancelado' in teacher.get(f'/profesor/examenes/{exam_id}/seguimiento', base_url=base).data
    assert write(teacher, f'/profesor/entregas/{attempt_id}', {}, teacher_token).status_code == 409
    with app.app_context():
        stored = db.session.get(ExamAttempt, attempt_id)
        assert (stored.status, stored.cancellation_reason, stored.total_score) == ('cancelled', reason, None)
        assert stored.responses[0].answer_text == 'Guardado antes del cierre'
