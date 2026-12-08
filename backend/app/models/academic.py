from datetime import datetime, timezone

from app.extensions import db


class Group(db.Model):
    __tablename__ = "grupos"
    __table_args__ = (
        db.UniqueConstraint("teacher_id", "code", name="uq_group_teacher_code"),
    )

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    code = db.Column(db.String(30), nullable=False)
    subject = db.Column(db.String(120), nullable=True)
    teacher_id = db.Column(
        db.Integer,
        db.ForeignKey("usuarios.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    teacher = db.relationship("User", foreign_keys=[teacher_id])
    memberships = db.relationship(
        "GroupMembership",
        back_populates="group",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    @property
    def students(self):
        return [membership.student for membership in self.memberships]


class GroupMembership(db.Model):
    __tablename__ = "grupo_miembros"
    __table_args__ = (
        db.UniqueConstraint("group_id", "student_id", name="uq_group_student"),
    )

    id = db.Column(db.Integer, primary_key=True)
    group_id = db.Column(
        db.Integer,
        db.ForeignKey("grupos.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    student_id = db.Column(
        db.Integer,
        db.ForeignKey("usuarios.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    enrolled_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    is_active = db.Column(db.Boolean, nullable=False, default=True)

    group = db.relationship("Group", back_populates="memberships")
    student = db.relationship("User", foreign_keys=[student_id])


class Question(db.Model):
    __tablename__ = "preguntas"

    id = db.Column(db.Integer, primary_key=True)
    teacher_id = db.Column(
        db.Integer,
        db.ForeignKey("usuarios.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    prompt = db.Column(db.Text, nullable=False)
    question_type = db.Column(
        db.String(30), nullable=False, default="multiple_choice"
    )
    topic = db.Column(db.String(120), nullable=True)
    difficulty = db.Column(db.String(20), nullable=False, default="media")
    points = db.Column(db.Numeric(8, 2), nullable=False, default=1)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    teacher = db.relationship("User", foreign_keys=[teacher_id])
    options = db.relationship(
        "QuestionOption",
        back_populates="question",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="QuestionOption.position",
    )


class QuestionOption(db.Model):
    __tablename__ = "opciones_pregunta"
    __table_args__ = (
        db.UniqueConstraint(
            "question_id", "position", name="uq_question_option_position"
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    question_id = db.Column(
        db.Integer,
        db.ForeignKey("preguntas.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    text = db.Column(db.Text, nullable=False)
    is_correct = db.Column(db.Boolean, nullable=False, default=False)
    position = db.Column(db.Integer, nullable=False, default=1)

    question = db.relationship("Question", back_populates="options")


class Exam(db.Model):
    __tablename__ = "examenes"
    __table_args__ = (
        db.CheckConstraint("duration_minutes > 0", name="ck_exam_duration"),
    )

    id = db.Column(db.Integer, primary_key=True)
    teacher_id = db.Column(
        db.Integer,
        db.ForeignKey("usuarios.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    group_id = db.Column(
        db.Integer,
        db.ForeignKey("grupos.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    title = db.Column(db.String(180), nullable=False)
    description = db.Column(db.Text, nullable=True)
    instructions = db.Column(db.Text, nullable=True)
    duration_minutes = db.Column(db.Integer, nullable=False, default=45)
    status = db.Column(db.String(20), nullable=False, default="draft")
    shuffle_questions = db.Column(db.Boolean, nullable=False, default=False)
    shuffle_options = db.Column(db.Boolean, nullable=False, default=False)
    starts_at = db.Column(db.DateTime(timezone=True), nullable=True)
    ends_at = db.Column(db.DateTime(timezone=True), nullable=True)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    published_at = db.Column(db.DateTime(timezone=True), nullable=True)

    teacher = db.relationship("User", foreign_keys=[teacher_id])
    group = db.relationship("Group")
    exam_questions = db.relationship(
        "ExamQuestion",
        back_populates="exam",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="ExamQuestion.position",
    )
    assignments = db.relationship(
        "ExamAssignment",
        back_populates="exam",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class ExamQuestion(db.Model):
    __tablename__ = "examen_preguntas"
    __table_args__ = (
        db.UniqueConstraint("exam_id", "question_id", name="uq_exam_question"),
        db.UniqueConstraint("exam_id", "position", name="uq_exam_question_position"),
    )

    id = db.Column(db.Integer, primary_key=True)
    exam_id = db.Column(
        db.Integer,
        db.ForeignKey("examenes.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    question_id = db.Column(
        db.Integer,
        db.ForeignKey("preguntas.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    position = db.Column(db.Integer, nullable=False)
    points = db.Column(db.Numeric(8, 2), nullable=False)

    exam = db.relationship("Exam", back_populates="exam_questions")
    question = db.relationship("Question")


class ExamAssignment(db.Model):
    __tablename__ = "examen_asignaciones"
    __table_args__ = (
        db.CheckConstraint(
            "(group_id IS NOT NULL AND student_id IS NULL) OR "
            "(group_id IS NULL AND student_id IS NOT NULL)",
            name="ck_exam_assignment_one_target",
        ),
        db.UniqueConstraint(
            "exam_id", "group_id", name="uq_exam_group_assignment"
        ),
        db.UniqueConstraint(
            "exam_id", "student_id", name="uq_exam_student_assignment"
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    exam_id = db.Column(
        db.Integer,
        db.ForeignKey("examenes.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    group_id = db.Column(
        db.Integer,
        db.ForeignKey("grupos.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    student_id = db.Column(
        db.Integer,
        db.ForeignKey("usuarios.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    assigned_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    exam = db.relationship("Exam", back_populates="assignments")
    group = db.relationship("Group")
    student = db.relationship("User", foreign_keys=[student_id])


class ExamAttempt(db.Model):
    __tablename__ = "intentos_examen"
    __table_args__ = (
        db.UniqueConstraint("exam_id", "student_id", name="uq_exam_student_attempt"),
    )

    id = db.Column(db.Integer, primary_key=True)
    exam_id = db.Column(
        db.Integer,
        db.ForeignKey("examenes.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    student_id = db.Column(
        db.Integer,
        db.ForeignKey("usuarios.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    status = db.Column(db.String(20), nullable=False, default="in_progress")
    started_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    deadline_at = db.Column(db.DateTime(timezone=True), nullable=False)
    submitted_at = db.Column(db.DateTime(timezone=True), nullable=True)
    auto_score = db.Column(db.Numeric(8, 2), nullable=False, default=0)
    manual_score = db.Column(db.Numeric(8, 2), nullable=False, default=0)
    total_score = db.Column(db.Numeric(8, 2), nullable=True)
    feedback = db.Column(db.Text, nullable=True)
    graded_at = db.Column(db.DateTime(timezone=True), nullable=True)
    cancellation_reason = db.Column(db.String(24), nullable=True)

    exam = db.relationship("Exam")
    student = db.relationship("User", foreign_keys=[student_id])
    responses = db.relationship(
        "StudentResponse",
        back_populates="attempt",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class StudentResponse(db.Model):
    __tablename__ = "respuestas_estudiante"
    __table_args__ = (
        db.UniqueConstraint(
            "attempt_id", "question_id", name="uq_attempt_question_response"
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    attempt_id = db.Column(
        db.Integer,
        db.ForeignKey("intentos_examen.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    question_id = db.Column(
        db.Integer,
        db.ForeignKey("preguntas.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    selected_option_id = db.Column(
        db.Integer,
        db.ForeignKey("opciones_pregunta.id", ondelete="RESTRICT"),
        nullable=True,
    )
    answer_text = db.Column(db.Text, nullable=True)
    awarded_points = db.Column(db.Numeric(8, 2), nullable=True)
    feedback = db.Column(db.Text, nullable=True)
    saved_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    attempt = db.relationship("ExamAttempt", back_populates="responses")
    question = db.relationship("Question")
    selected_option = db.relationship(
        "QuestionOption", foreign_keys=[selected_option_id]
    )
