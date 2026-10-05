from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    email = db.Column(db.String(100), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="admin")

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Program(db.Model):
    __tablename__ = "programs"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    capacity = db.Column(db.Integer, nullable=False)  # number of students

    batches = db.relationship("Batch", backref="program", cascade="all, delete-orphan")
    courses = db.relationship("Course", backref="program", cascade="all, delete-orphan")


class Batch(db.Model):
    """A program can be split into batches (e.g. A1, A2) for lab sessions."""

    __tablename__ = "batches"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(20), nullable=False)
    program_id = db.Column(db.Integer, db.ForeignKey("programs.id"), nullable=False)


class Professor(db.Model):
    __tablename__ = "professors"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    email = db.Column(db.String(100), unique=True, nullable=False)
    max_hours = db.Column(db.Integer, nullable=False, default=20)  # max teaching hours per week

    unavailable_slots = db.relationship("ProfessorUnavailability", backref="professor",
                                        cascade="all, delete-orphan")


class ProfessorUnavailability(db.Model):
    """A (day, slot) when a professor cannot teach."""

    __tablename__ = "professor_unavailability"

    id = db.Column(db.Integer, primary_key=True)
    professor_id = db.Column(db.Integer, db.ForeignKey("professors.id"), nullable=False)
    day = db.Column(db.String(10), nullable=False)
    slot = db.Column(db.Integer, nullable=False)  # 1 to 8


class Room(db.Model):
    __tablename__ = "rooms"

    room_no = db.Column(db.String(10), primary_key=True)
    name = db.Column(db.String(50), nullable=False)
    capacity = db.Column(db.Integer, nullable=False)
    room_type = db.Column(db.String(10), nullable=False)  # "lecture" or "lab"


class Course(db.Model):
    __tablename__ = "courses"

    code = db.Column(db.String(10), primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    program_id = db.Column(db.Integer, db.ForeignKey("programs.id"), nullable=False)
    professor_id = db.Column(db.Integer, db.ForeignKey("professors.id"))
    weekly_hours = db.Column(db.Integer, nullable=False)
    is_lab = db.Column(db.Boolean, nullable=False, default=False)
    batch_division = db.Column(db.Boolean, nullable=False, default=False)
    # Courses with the same elective_group are alternatives: students pick one,
    # so all of them run at the same time.
    elective_group = db.Column(db.String(20))

    professor = db.relationship("Professor")


class TimetableEntry(db.Model):
    """One scheduled hour of a course."""

    __tablename__ = "timetable_entries"

    id = db.Column(db.Integer, primary_key=True)
    program_id = db.Column(db.Integer, db.ForeignKey("programs.id"), nullable=False)
    course_code = db.Column(db.String(10), db.ForeignKey("courses.code"), nullable=False)
    professor_id = db.Column(db.Integer, db.ForeignKey("professors.id"), nullable=False)
    room_no = db.Column(db.String(10), db.ForeignKey("rooms.room_no"), nullable=False)
    day = db.Column(db.String(10), nullable=False)
    slot = db.Column(db.Integer, nullable=False)  # 1 to 8
    batch = db.Column(db.String(20))  # only for batch-wise labs

    program = db.relationship("Program")
    course = db.relationship("Course")
    professor = db.relationship("Professor")
