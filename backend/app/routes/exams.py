from collections import Counter
from csv import QUOTE_ALL, writer
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from io import StringIO
import re

from flask import Blueprint, Response, abort, current_app, flash, g, jsonify, redirect, render_template, request, url_for
from sqlalchemy import and_, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import selectinload

from app.exam_completion import CANCELLATION_REASONS, finalize_attempt
from app.extensions import db
from app.models import (
    Exam, ExamAssignment, ExamAttempt, ExamQuestion, Group, GroupMembership, Question, QuestionOption,
    StudentResponse, User,
)
from app.routes.auth import permission_required
from app.routes.dashboard import _context, _student_exams
from app.routes.groups import valid_text

exams_bp = Blueprint('exams', __name__)
PROGRESS_LABELS = {
    'not_started': 'Sin iniciar',
    'in_progress': 'En curso',
    'submitted': 'Pendiente de calificación',
    'graded': 'Calificado',
    'cancelled': 'Cancelado',
}


def _now():
    return datetime.now(timezone.utc)


def _owned_exam(exam_id, *, lock=False):
    if g.current_user.role.name != 'profesor':
        abort(403)
    query = select(Exam).where(Exam.id == exam_id, Exam.teacher_id == g.current_user.id)
    exam = db.session.scalar(query.with_for_update() if lock else query)
    if exam is None:
        abort(404)
    return exam


def _draft(exam_id):
    exam = _owned_exam(exam_id, lock=True)
    if exam.status != 'draft':
        abort(409, 'El examen ya fue publicado.')
    return exam


def _group_query():
    return select(Group).where(Group.teacher_id == g.current_user.id, Group.is_active.is_(True))


def _go_to_composer(exam_id):
    return redirect(url_for('exams.compose', exam_id=exam_id), code=303)


@exams_bp.get('/profesor/examenes/<int:exam_id>')
@permission_required('exams.read')
def compose(exam_id):
    exam = _owned_exam(exam_id)
    role = g.current_user.role
    return render_template(
        'profesor/exam_composer.html', exam=exam,
        groups=db.session.scalars(_group_query().order_by(Group.name)).all(),
        can_add=role.has_permission('exams.update') and role.has_permission('questions.manage'),
        can_publish=role.has_permission('exams.update') and role.has_permission('groups.manage'),
        can_track=role.has_permission('results.read'),
        **_context(g.current_user, 'profesor', 'profesor_builder', exam.title, '/profesor'),
    )


def _exam_progress(exam):
    direct = select(ExamAssignment.student_id).where(ExamAssignment.exam_id == exam.id, ExamAssignment.student_id.is_not(None))
    group = (
        select(GroupMembership.student_id)
        .join(ExamAssignment, ExamAssignment.group_id == GroupMembership.group_id)
        .join(Group, Group.id == GroupMembership.group_id)
        .where(ExamAssignment.exam_id == exam.id, Group.teacher_id == exam.teacher_id,
               Group.is_active.is_(True), GroupMembership.is_active.is_(True))
    )
    query = (
        select(User.name, User.student_code, ExamAttempt)
        .outerjoin(ExamAttempt, and_(ExamAttempt.student_id == User.id, ExamAttempt.exam_id == exam.id))
        .where(or_(ExamAttempt.id.is_not(None), and_(
            User.is_active.is_(True), User.role.has(name='estudiante'),
            or_(User.id.in_(direct), User.id.in_(group)),
        )))
        .order_by(User.name, User.id)
    )
    for name, student_code, attempt in db.session.execute(query):
        if attempt is None:
            status = 'not_started'
        elif attempt.status == 'cancelled':
            status = 'cancelled'
        elif attempt.submitted_at is None:
            status = 'in_progress'
        elif attempt.graded_at is None:
            status = 'submitted'
        else:
            status = 'graded'
        yield name, student_code, attempt, status


@exams_bp.get('/profesor/examenes/<int:exam_id>/seguimiento')
@permission_required('results.read')
def progress(exam_id):
    exam = _owned_exam(exam_id)
    rows = list(_exam_progress(exam))
    counts = Counter(status for _, _, _, status in rows)
    return render_template(
        'profesor/exam_progress.html', exam=exam, rows=rows, counts=counts, labels=PROGRESS_LABELS,
        cancellation_reasons=CANCELLATION_REASONS,
        can_grade=g.current_user.role.has_permission('responses.grade'),
        **_context(g.current_user, 'profesor', 'profesor_grading', 'Seguimiento', '/profesor'),
    )


def _spreadsheet_text(value):
    text = value or ''
    return "'" + text if text.lstrip().startswith(('=', '+', '-', '@')) or text.startswith(('\t', '\r', '\n')) else text


@exams_bp.get('/profesor/examenes/<int:exam_id>/seguimiento.csv')
@permission_required('results.read')
def progress_csv(exam_id):
    exam = _owned_exam(exam_id)
    output = StringIO(newline='')
    csv = writer(output, quoting=QUOTE_ALL)
    csv.writerow(['Estudiante', 'Matrícula', 'Estado', 'Fecha de cierre (UTC)', 'Puntaje', 'Motivo de cancelación'])
    for name, student_code, attempt, status in _exam_progress(exam):
        submitted = attempt.submitted_at.astimezone(timezone.utc).isoformat() if attempt and attempt.submitted_at else ''
        csv.writerow([_spreadsheet_text(name), _spreadsheet_text(student_code),
                      PROGRESS_LABELS[status], submitted, attempt.total_score if status == 'graded' else '',
                      CANCELLATION_REASONS.get(attempt.cancellation_reason, '') if attempt else ''])
    return Response('\ufeff' + output.getvalue(), content_type='text/csv; charset=utf-8',
                    headers={'Content-Disposition': f'attachment; filename="examen-{exam.id}-seguimiento.csv"'})


@exams_bp.post('/profesor/examenes/<int:exam_id>/preguntas')
@permission_required('exams.update')
def add_question(exam_id):
    if not g.current_user.role.has_permission('questions.manage'):
        abort(403)
    exam = _draft(exam_id)
    prompt = request.form.get('prompt', '')
    kind = request.form.get('kind')
    options = request.form.get('options', '').strip().splitlines() if kind == 'multiple_choice' else []
    correct = request.form.get('correct', '')
    points = request.form.get('points', '')
    if (
        not valid_text(prompt, 4000) or kind not in {'multiple_choice', 'open'}
        or not re.fullmatch(r'[0-9]{1,3}(?:\.[0-9]{1,2})?', points)
        or Decimal(points) <= 0 or len(exam.exam_questions) >= 50
        or (kind == 'multiple_choice' and (
            not 2 <= len(options) <= 6 or any(not valid_text(option, 500) for option in options)
            or not re.fullmatch('[1-6]', correct) or int(correct) > len(options)
        ))
    ):
        flash('Revisa el enunciado, el puntaje y las opciones. El máximo es de 50 preguntas.', 'error')
        return _go_to_composer(exam.id)
    question = Question(teacher_id=exam.teacher_id, prompt=prompt.strip(), question_type=kind, points=Decimal(points))
    for index, option in enumerate(options, 1):
        question.options.append(QuestionOption(text=option.strip(), position=index, is_correct=index == int(correct)))
    position = max((item.position for item in exam.exam_questions), default=0) + 1
    exam.exam_questions.append(ExamQuestion(question=question, position=position, points=question.points))
    db.session.commit()
    return _go_to_composer(exam.id)


@exams_bp.post('/profesor/examenes/<int:exam_id>/publicar')
@permission_required('exams.update')
def publish(exam_id):
    if not g.current_user.role.has_permission('groups.manage'):
        abort(403)
    exam = _draft(exam_id)
    group_id = request.form.get('group_id', type=int)
    group = db.session.scalar(_group_query().where(Group.id == group_id).with_for_update())
    if group is None or not exam.exam_questions:
        flash('Selecciona un grupo activo propio y añade al menos una pregunta.', 'error')
        return _go_to_composer(exam.id)
    exam.group = group
    if not any(assignment.group_id == group.id for assignment in exam.assignments):
        exam.assignments.append(ExamAssignment(group=group))
    exam.status = 'published'
    exam.published_at = _now()
    db.session.commit()
    current_app.logger.info('exam.published actor_id=%d exam_id=%d group_id=%d', g.current_user.id, exam.id, group.id)
    return _go_to_composer(exam.id)


def _eligible_exam(exam_id, now, *, include_closed=False):
    if g.current_user.role.name != 'estudiante':
        abort(403)
    exam = db.session.scalar(_student_exams(g.current_user.id, now, include_closed=include_closed).where(Exam.id == exam_id))
    if exam is None:
        abort(404)
    if exam.starts_at and exam.starts_at > now:
        abort(409, 'El examen aún no está abierto.')
    return exam


@exams_bp.post('/estudiante/examenes/<int:exam_id>/iniciar')
@permission_required('exams.take')
def start(exam_id):
    now = _now()
    exam = _eligible_exam(exam_id, now)
    if not exam.exam_questions:
        abort(409, 'El examen aún no tiene preguntas.')
    deadline = now + timedelta(minutes=exam.duration_minutes)
    if exam.ends_at:
        deadline = min(deadline, exam.ends_at)
    statement = insert(ExamAttempt).values(
        exam_id=exam.id, student_id=g.current_user.id, started_at=now, deadline_at=deadline,
    ).on_conflict_do_nothing(index_elements=[ExamAttempt.exam_id, ExamAttempt.student_id])
    db.session.execute(statement)
    attempt = db.session.scalar(select(ExamAttempt).where(
        ExamAttempt.exam_id == exam.id, ExamAttempt.student_id == g.current_user.id,
    ))
    db.session.commit()
    return redirect(url_for('exams.room', attempt_id=attempt.id), code=303)


def _student_attempt(attempt_id, *, lock=False):
    if g.current_user.role.name != 'estudiante':
        abort(403)
    query = select(ExamAttempt).where(ExamAttempt.id == attempt_id, ExamAttempt.student_id == g.current_user.id)
    attempt = db.session.scalar(query.with_for_update() if lock else query)
    if attempt is None:
        abort(404)
    if attempt.submitted_at is None:
        _eligible_exam(attempt.exam_id, _now(), include_closed=True)
    return attempt


def _deadline(attempt):
    return min(attempt.deadline_at, attempt.exam.ends_at) if attempt.exam.ends_at else attempt.deadline_at


@exams_bp.get('/estudiante/intentos/<int:attempt_id>')
@permission_required('exams.take')
def room(attempt_id):
    attempt = _student_attempt(attempt_id)
    if attempt.submitted_at is not None:
        return redirect(url_for('dashboard.estudiante_history'))
    return render_template(
        'estudiante/attempt.html', attempt=attempt, deadline=_deadline(attempt), now=_now(),
        responses={answer.question_id: answer for answer in attempt.responses},
        **_context(g.current_user, 'estudiante', 'estudiante_dashboard', attempt.exam.title, '/estudiante'),
    )


@exams_bp.get('/estudiante/intentos/<int:attempt_id>/plazo')
@permission_required('exams.take')
def remaining_time(attempt_id):
    attempt = _student_attempt(attempt_id)
    remaining = max(0, int((_deadline(attempt) - _now()).total_seconds() * 1000))
    return jsonify(remaining_ms=remaining if attempt.submitted_at is None else 0)


@exams_bp.put('/estudiante/intentos/<int:attempt_id>/respuestas/<int:question_id>')
@permission_required('exams.take')
def save_answer(attempt_id, question_id):
    attempt = _student_attempt(attempt_id, lock=True)
    if attempt.submitted_at is not None or _now() >= _deadline(attempt):
        return jsonify(error='El intento está cerrado. Solo cuentan las respuestas ya guardadas.'), 409
    item = db.session.scalar(select(ExamQuestion).where(
        ExamQuestion.exam_id == attempt.exam_id, ExamQuestion.question_id == question_id,
    ))
    if item is None:
        abort(404)
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify(error='Respuesta inválida.'), 400
    option_id = None
    answer_text = None
    if item.question.question_type == 'multiple_choice':
        option_id = payload.get('option_id')
        if type(option_id) is not int or not any(option.id == option_id for option in item.question.options):
            return jsonify(error='La opción no pertenece a esta pregunta.'), 400
    elif item.question.question_type == 'open':
        answer_text = payload.get('text')
        if not valid_text(answer_text, 4000, allow_blank=True) or len(answer_text) > 4000:
            return jsonify(error='La respuesta debe tener como máximo 4000 caracteres.'), 400
    else:
        abort(409)
    answer = db.session.scalar(select(StudentResponse).where(
        StudentResponse.attempt_id == attempt.id, StudentResponse.question_id == question_id,
    ))
    if answer is None:
        answer = StudentResponse(attempt_id=attempt.id, question_id=question_id)
        db.session.add(answer)
    if _now() >= _deadline(attempt):
        return jsonify(error='El plazo terminó antes de guardar.'), 409
    answer.selected_option_id = option_id
    answer.answer_text = answer_text
    db.session.commit()
    return jsonify(saved=True)


@exams_bp.post('/estudiante/intentos/<int:attempt_id>/entregar')
@permission_required('exams.take')
def submit(attempt_id):
    attempt = _student_attempt(attempt_id, lock=True)
    if finalize_attempt(attempt, min(_now(), _deadline(attempt))):
        db.session.commit()
        current_app.logger.info('exam.submitted actor_id=%d attempt_id=%d', g.current_user.id, attempt.id)
    return redirect(url_for('dashboard.estudiante_history'), code=303)


@exams_bp.post('/estudiante/intentos/<int:attempt_id>/cancelar')
@permission_required('exams.take')
def cancel_attempt(attempt_id):
    attempt = _student_attempt(attempt_id, lock=True)
    data = request.get_json(silent=True)
    reason = data.get('reason') if isinstance(data, dict) else None
    if not isinstance(reason, str) or reason not in CANCELLATION_REASONS:
        return jsonify(error='Motivo de cancelación inválido.'), 400
    now = _now()
    if attempt.submitted_at is None and now >= _deadline(attempt):
        finalize_attempt(attempt, _deadline(attempt))
        db.session.commit()
    elif attempt.submitted_at is None:
        attempt.status = 'cancelled'
        attempt.submitted_at = now
        attempt.cancellation_reason = reason
        db.session.commit()
        current_app.logger.info('exam.cancelled attempt_id=%d reason=%s', attempt_id, reason)
    return jsonify(history_url=url_for('dashboard.estudiante_history'))


@exams_bp.route('/profesor/entregas/<int:attempt_id>', methods=['GET', 'POST'])
@permission_required('responses.grade')
def grade(attempt_id):
    if g.current_user.role.name != 'profesor':
        abort(403)
    query = select(ExamAttempt).join(ExamAttempt.exam).options(selectinload(ExamAttempt.responses)).where(
        ExamAttempt.id == attempt_id, Exam.teacher_id == g.current_user.id, ExamAttempt.submitted_at.is_not(None),
    )
    if request.method == 'POST':
        query = query.with_for_update(of=ExamAttempt)
    attempt = db.session.scalar(query)
    if attempt is None:
        abort(404)
    if attempt.status == 'cancelled':
        abort(409, 'El intento cancelado no se puede calificar.')
    questions = {item.question_id: item for item in attempt.exam.exam_questions if item.question.question_type == 'open'}
    items = [(questions[answer.question_id], answer) for answer in attempt.responses
             if answer.question_id in questions and (answer.answer_text or '').strip()]
    if request.method == 'POST':
        if attempt.graded_at is not None or not items:
            abort(409)
        feedback = request.form.get('feedback', '')
        marks = [request.form.get(f'points_{answer.id}', '') for _, answer in items]
        if not valid_text(feedback, 4000, allow_blank=True) or any(
            not re.fullmatch(r'[0-9]{1,6}(?:\.[0-9]{1,2})?', mark) or Decimal(mark) > item.points
            for (item, _), mark in zip(items, marks, strict=True)
        ):
            flash('Indica un puntaje válido para cada respuesta y revisa la retroalimentación.', 'error')
            return redirect(url_for('exams.grade', attempt_id=attempt.id), code=303)
        for (_, answer), mark in zip(items, marks, strict=True):
            answer.awarded_points = Decimal(mark)
        attempt.manual_score = sum((Decimal(mark) for mark in marks), Decimal(0))
        attempt.total_score = attempt.auto_score + attempt.manual_score
        attempt.feedback = feedback.strip()
        attempt.graded_at = _now()
        attempt.status = 'graded'
        db.session.commit()
        current_app.logger.info('exam.graded actor_id=%d attempt_id=%d', g.current_user.id, attempt.id)
        return redirect(url_for('dashboard.profesor_submissions'), code=303)
    return render_template(
        'profesor/grade_attempt.html', attempt=attempt, items=items,
        **_context(g.current_user, 'profesor', 'profesor_grading', 'Calificar entrega', '/profesor'),
    )
