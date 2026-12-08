from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from app.extensions import db
from app.models import Exam, ExamAttempt, ExamQuestion, Question

CANCELLATION_REASONS = {
    'tab_hidden': 'La pestaña del examen dejó de estar visible.',
    'pointer_pattern': 'Se detectó un patrón repetido de movimientos bruscos del puntero.',
}


def finalize_attempt(attempt, submitted_at):
    """Califica una entrega cuyo intento está bloqueado por la transacción."""
    if attempt.submitted_at is not None:
        return False

    responses = {item.question_id: item for item in attempt.responses}
    score = Decimal(0)
    pending = False
    for item in attempt.exam.exam_questions:
        response = responses.get(item.question_id)
        if response is None:
            continue
        if item.question.question_type == 'open' and (response.answer_text or '').strip():
            pending = True
            continue
        correct = response.selected_option_id is not None and any(
            option.id == response.selected_option_id and option.is_correct for option in item.question.options
        )
        response.awarded_points = item.points if correct else Decimal(0)
        score += response.awarded_points
    attempt.auto_score = score
    attempt.submitted_at = submitted_at
    attempt.status = 'submitted' if pending else 'graded'
    if not pending:
        attempt.total_score = score
        attempt.graded_at = submitted_at
    return True


def close_expired_batch(batch_size=25):
    now = datetime.now(timezone.utc)
    deadline = func.least(ExamAttempt.deadline_at, func.coalesce(Exam.ends_at, ExamAttempt.deadline_at))
    query = (
        select(ExamAttempt, deadline.label('effective_deadline'))
        .join(ExamAttempt.exam)
        .options(
            selectinload(ExamAttempt.responses),
            selectinload(ExamAttempt.exam).selectinload(Exam.exam_questions)
            .selectinload(ExamQuestion.question).selectinload(Question.options),
        )
        .where(ExamAttempt.submitted_at.is_(None), ExamAttempt.status == 'in_progress', deadline <= now)
        .order_by(deadline, ExamAttempt.id)
        .limit(batch_size)
        .with_for_update(of=ExamAttempt, skip_locked=True)
    )
    attempts = db.session.execute(query).all()
    for attempt, effective_deadline in attempts:
        finalize_attempt(attempt, effective_deadline)
    db.session.commit()
    return len(attempts)
