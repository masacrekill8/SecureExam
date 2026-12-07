from flask import Blueprint, current_app, jsonify, request, g
from sqlalchemy import select, or_
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import Group, GroupMembership, User
from app.routes.auth import permission_required


groups_bp = Blueprint("groups", __name__, url_prefix="/api")


def valid_text(value, max_length, allow_blank=False):
    if not isinstance(value, str) or len(value.strip()) > max_length:
        return False
    try:
        encoded = value.encode()
    except UnicodeEncodeError:
        return False
    return b"\0" not in encoded and (allow_blank or bool(value.strip()))


def is_admin():
    return g.current_user.role.name == "administrador"


def get_group(group_id):
    query = select(Group).where(Group.id == group_id)

    # Los profesores solo pueden acceder a sus propios grupos.
    if not is_admin():
        query = query.where(Group.teacher_id == g.current_user.id)

    return db.session.execute(query).scalar_one_or_none()


def group_to_dict(group, include_students=False):
    data = {
        "id": group.id,
        "name": group.name,
        "code": group.code,
        "subject": group.subject,
        "teacher_id": group.teacher_id,
        "is_active": group.is_active,
        "created_at": group.created_at.isoformat(),
    }

    if include_students:
        memberships = db.session.execute(
            select(GroupMembership, User)
            .join(User, User.id == GroupMembership.student_id)
            .where(
                GroupMembership.group_id == group.id,
                GroupMembership.is_active.is_(True),
                User.is_active.is_(True),
            )
            .order_by(User.name)
        ).all()

        data["students"] = [
            {
                "id": student.id,
                "name": student.name,
                "email": student.email,
                "student_code": student.student_code,
                "enrolled_at": membership.enrolled_at.isoformat(),
            }
            for membership, student in memberships
        ]

    return data


@groups_bp.get("/groups")
@permission_required("groups.read")
def list_groups():
    query = select(Group).order_by(Group.created_at.desc())

    if not is_admin():
        query = query.where(Group.teacher_id == g.current_user.id)

    groups = db.session.execute(query).scalars().all()

    return jsonify({
        "groups": [group_to_dict(group) for group in groups]
    }), 200


@groups_bp.post("/groups")
@permission_required("groups.manage")
def create_group():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "El cuerpo JSON es inválido."}), 400

    name = data.get("name")
    code = data.get("code")
    subject = data.get("subject")

    if not valid_text(name, 120):
        return jsonify({"error": "Nombre de grupo inválido."}), 400

    if not valid_text(code, 30):
        return jsonify({"error": "Código de grupo inválido."}), 400

    if subject is not None:
        if not valid_text(subject, 120, allow_blank=True):
            return jsonify({"error": "Asignatura inválida."}), 400
        subject = subject.strip() or None

    if is_admin():
        teacher_id = data.get("teacher_id")

        if not isinstance(teacher_id, int) or isinstance(teacher_id, bool):
            return jsonify({
                "error": "El administrador debe indicar un teacher_id válido."
            }), 400

        teacher = db.session.get(User, teacher_id)

        if (
            teacher is None
            or not teacher.is_active
            or teacher.role is None
            or teacher.role.name != "profesor"
        ):
            return jsonify({
                "error": "El usuario indicado no es un profesor activo."
            }), 400
    else:
        teacher_id = g.current_user.id

    group = Group(
        name=name.strip(),
        code=code.strip(),
        subject=subject,
        teacher_id=teacher_id,
        is_active=True,
    )

    db.session.add(group)

    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({
            "error": "Ya existe un grupo con ese código para este profesor."
        }), 409

    current_app.logger.info('groups.created actor_id=%d group_id=%d', g.current_user.id, group.id)
    return jsonify({
        "message": "Grupo creado correctamente.",
        "group": group_to_dict(group),
    }), 201


@groups_bp.get("/groups/<int:group_id>")
@permission_required("groups.read")
def get_group_detail(group_id):
    group = get_group(group_id)

    if group is None:
        return jsonify({"error": "Grupo no encontrado."}), 404

    return jsonify({
        "group": group_to_dict(group, include_students=True)
    }), 200


@groups_bp.patch("/groups/<int:group_id>")
@permission_required("groups.manage")
def update_group(group_id):
    group = get_group(group_id)

    if group is None:
        return jsonify({"error": "Grupo no encontrado."}), 404

    data = request.get_json(silent=True)

    if not isinstance(data, dict) or not data:
        return jsonify({"error": "No hay datos para actualizar."}), 400

    if "name" in data:
        name = data["name"]
        if not valid_text(name, 120):
            return jsonify({"error": "Nombre de grupo inválido."}), 400
        group.name = name.strip()

    if "code" in data:
        code = data["code"]
        if not valid_text(code, 30):
            return jsonify({"error": "Código de grupo inválido."}), 400
        group.code = code.strip()

    if "subject" in data:
        subject = data["subject"]
        if subject is not None and not valid_text(subject, 120, allow_blank=True):
            return jsonify({"error": "Asignatura inválida."}), 400
        group.subject = subject.strip() or None if isinstance(subject, str) else None

    if "is_active" in data:
        if not isinstance(data["is_active"], bool):
            return jsonify({"error": "is_active debe ser booleano."}), 400
        group.is_active = data["is_active"]

    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({
            "error": "Ya existe un grupo con ese código para este profesor."
        }), 409

    current_app.logger.info('groups.updated actor_id=%d group_id=%d', g.current_user.id, group.id)
    return jsonify({
        "message": "Grupo actualizado correctamente.",
        "group": group_to_dict(group),
    }), 200


@groups_bp.get("/students")
@groups_bp.post("/students/search")
@permission_required("students.read")
def list_students():
    if request.method == "POST":
        data = request.get_json(silent=True)
        search = data.get("q") if isinstance(data, dict) else None
    else:
        search = request.args.get("q", "")
    if not valid_text(search, 254, allow_blank=True):
        return jsonify({"error": "Búsqueda inválida."}), 400
    search = search.strip()
    if not is_admin() and len(search) < 3:
        return jsonify(students=[]), 200

    query = (
        select(User)
        .where(
            User.is_active.is_(True),
            User.role.has(name="estudiante"),
        )
        .order_by(User.name)
        .limit(100)
    )

    if search:
        query = query.where(
            or_(
                User.name.icontains(search, autoescape=True),
                User.email.icontains(search, autoescape=True),
                User.student_code.icontains(search, autoescape=True),
            )
        )

    students = db.session.execute(query).scalars().all()

    return jsonify({
        "students": [
            {
                "id": student.id,
                "name": student.name,
                "email": student.email,
                "student_code": student.student_code,
            }
            for student in students
        ]
    }), 200


@groups_bp.post("/groups/<int:group_id>/students")
@permission_required("students.manage")
def enroll_student(group_id):
    group = get_group(group_id)

    if group is None:
        return jsonify({"error": "Grupo no encontrado."}), 404

    if not group.is_active:
        return jsonify({"error": "No puedes inscribir en un grupo inactivo."}), 409

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "El cuerpo JSON es inválido."}), 400

    student_id = data.get("student_id")

    if not isinstance(student_id, int) or isinstance(student_id, bool):
        return jsonify({"error": "student_id debe ser un entero."}), 400

    student = db.session.get(User, student_id)

    if (
        student is None
        or not student.is_active
        or student.role is None
        or student.role.name != "estudiante"
    ):
        return jsonify({"error": "Estudiante activo no encontrado."}), 404

    membership = db.session.execute(
        select(GroupMembership).where(
            GroupMembership.group_id == group.id,
            GroupMembership.student_id == student.id,
        )
    ).scalar_one_or_none()

    if membership is not None:
        if membership.is_active:
            return jsonify({"error": "El estudiante ya está inscrito."}), 409

        membership.is_active = True
    else:
        membership = GroupMembership(
            group_id=group.id,
            student_id=student.id,
            is_active=True,
        )
        db.session.add(membership)

    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({"error": "No se pudo completar la inscripción."}), 409

    current_app.logger.info(
        'groups.enrolled actor_id=%d group_id=%d student_id=%d',
        g.current_user.id, group.id, student.id,
    )
    return jsonify({
        "message": "Estudiante inscrito correctamente.",
        "student": {
            "id": student.id,
            "name": student.name,
            "email": student.email,
        },
    }), 201


@groups_bp.delete("/groups/<int:group_id>/students/<int:student_id>")
@permission_required("students.manage")
def remove_student(group_id, student_id):
    group = get_group(group_id)

    if group is None:
        return jsonify({"error": "Grupo no encontrado."}), 404

    membership = db.session.execute(
        select(GroupMembership).where(
            GroupMembership.group_id == group.id,
            GroupMembership.student_id == student_id,
            GroupMembership.is_active.is_(True),
        )
    ).scalar_one_or_none()

    if membership is None:
        return jsonify({"error": "Inscripción activa no encontrada."}), 404

    membership.is_active = False
    db.session.commit()
    current_app.logger.info(
        'groups.unenrolled actor_id=%d group_id=%d student_id=%d',
        g.current_user.id, group.id, student_id,
    )

    return jsonify({
        "message": "Estudiante retirado del grupo correctamente."
    }), 200
