from functools import wraps

from flask import Blueprint, current_app, jsonify, redirect, request, session
from sqlalchemy import text

from . import services
from .errors import ApiError
from .models import db, Course, Professor, Program, Room, User
from .validation import (get_json_body, require_id_list, require_string,
                         require_string_list, validate_email)

api = Blueprint("api", __name__)


def login_required(view):
    """Only allow logged-in users to call this endpoint."""
    @wraps(view)
    def wrapper(*args, **kwargs):
        if not session.get("user_id"):
            raise ApiError("Please log in first", 401)
        return view(*args, **kwargs)
    return wrapper


# ---------- Pages & health ----------

@api.route("/")
def index():
    return redirect("/login1.html")


@api.route("/health")
def health():
    db.session.execute(text("SELECT 1"))  # fails if the database is down
    return jsonify({"status": "ok"})


# ---------- Authentication ----------

@api.route("/login", methods=["POST"])
def login():
    data = get_json_body(request)
    username = require_string(data, "username")
    password = require_string(data, "password")

    user = User.query.filter_by(username=username).first()
    if user is None or not user.check_password(password):
        raise ApiError("Invalid username or password", 401)

    session["user_id"] = user.id
    return jsonify({"message": "Login successful", "username": user.username, "role": user.role})


@api.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return jsonify({"message": "Logged out"})


@api.route("/reset-password", methods=["POST"])
def reset_password():
    data = get_json_body(request)
    email = validate_email(data.get("email"))
    # Sending real emails is out of scope; we only confirm the request.
    return jsonify({"message": f"If {email} is registered, a reset link will be sent."})


# ---------- Lookup data ----------

@api.route("/get_programs", methods=["GET"])
def get_programs():
    programs = Program.query.order_by(Program.id).all()
    return jsonify([{"program_id": p.id, "name": p.name} for p in programs])


@api.route("/get_courses", methods=["POST"])
def get_courses():
    data = get_json_body(request)
    program_ids = require_id_list(data, "program_ids")

    courses = (Course.query.filter(Course.program_id.in_(program_ids))
               .order_by(Course.program_id, Course.code).all())
    return jsonify([{
        "course_code": c.code,
        "name": c.name,
        "program": c.program.name,
        "is_lab": c.is_lab,
        "elective_group": c.elective_group,
    } for c in courses])


@api.route("/get_professors", methods=["GET"])
def get_professors():
    professors = Professor.query.order_by(Professor.name).all()
    return jsonify([{"prof_id": p.id, "name": p.name} for p in professors])


@api.route("/get_rooms", methods=["GET"])
def get_rooms():
    rooms = Room.query.order_by(Room.room_no).all()
    return jsonify([{"room_no": r.room_no, "name": r.name, "capacity": r.capacity,
                     "type": r.room_type} for r in rooms])


# ---------- Timetables ----------

@api.route("/generate_timetable", methods=["POST"])
@login_required
def generate():
    data = get_json_body(request)
    program_ids = require_id_list(data, "program_ids")
    course_codes = require_string_list(data, "course_codes")

    entries = services.create_timetable(program_ids, course_codes,
                                        current_app.config["SOLVER_TIME_LIMIT"])
    return jsonify({"message": "Timetable generated successfully!", "entries": len(entries)})


@api.route("/saved_timetables", methods=["GET"])
def saved_timetables():
    return jsonify(services.get_saved_timetables())


@api.route("/saved_timetables", methods=["DELETE"])
@login_required
def clear_all_timetables():
    deleted = services.clear_timetables()
    return jsonify({"message": "All timetables cleared", "deleted": deleted})


@api.route("/saved_timetables/<int:program_id>", methods=["DELETE"])
@login_required
def clear_program_timetable(program_id):
    deleted = services.clear_timetables(program_id)
    return jsonify({"message": "Timetable cleared", "deleted": deleted})


@api.route("/view_timetable/<int:program_id>", methods=["GET"])
def view_timetable(program_id):
    return jsonify(services.get_program_timetable(program_id))


@api.route("/view_professor_timetable/<string:name>", methods=["GET"])
def view_professor_timetable(name):
    return jsonify(services.get_professor_timetable(name))


@api.route("/view_room_timetable/<string:room_no>", methods=["GET"])
def view_room_timetable(room_no):
    return jsonify(services.get_room_timetable(room_no))
