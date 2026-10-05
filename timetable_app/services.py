"""
Reusable backend logic that sits between the routes and the database:
loading data for the scheduler, saving results, and building timetable views.
"""

from .constants import DAYS, TIMESLOTS
from .errors import NotFoundError, ValidationError
from .models import db, Program, Professor, Room, Course, TimetableEntry
from .scheduler import generate_timetable


# ---------- Generating timetables ----------

def load_scheduling_data(program_ids, course_codes):
    """Read everything the scheduler needs from the database as plain dicts."""
    programs = Program.query.filter(Program.id.in_(program_ids)).all()
    found_ids = {p.id for p in programs}
    missing_ids = [pid for pid in program_ids if pid not in found_ids]
    if missing_ids:
        raise NotFoundError(f"Program(s) not found: {missing_ids}")

    courses = Course.query.filter(Course.code.in_(course_codes)).all()
    found_codes = {c.code for c in courses}
    missing_codes = [code for code in course_codes if code not in found_codes]
    if missing_codes:
        raise NotFoundError(f"Course(s) not found: {missing_codes}")

    for course in courses:
        if course.program_id not in found_ids:
            raise ValidationError(f"Course {course.code} does not belong to the selected programs")

    # Slots already used by other programs' saved timetables must stay free
    other_entries = TimetableEntry.query.filter(~TimetableEntry.program_id.in_(program_ids)).all()

    professors = {}
    for professor in Professor.query.all():
        unavailable = [(u.day, u.slot) for u in professor.unavailable_slots]
        unavailable += [(e.day, e.slot) for e in other_entries if e.professor_id == professor.id]
        professors[professor.id] = {
            "name": professor.name,
            "max_hours": professor.max_hours,
            "unavailable": unavailable,
        }

    rooms = {}
    for room in Room.query.all():
        rooms[room.room_no] = {
            "capacity": room.capacity,
            "type": room.room_type,
            "unavailable": [(e.day, e.slot) for e in other_entries if e.room_no == room.room_no],
        }

    programs_data = {
        p.id: {"name": p.name, "capacity": p.capacity, "batches": [b.name for b in p.batches]}
        for p in programs
    }
    courses_data = [course_to_dict(c) for c in courses]
    return programs_data, professors, rooms, courses_data


def course_to_dict(course):
    return {
        "code": course.code,
        "name": course.name,
        "program_id": course.program_id,
        "professor_id": course.professor_id,
        "weekly_hours": course.weekly_hours,
        "is_lab": course.is_lab,
        "batch_division": course.batch_division,
        "elective_group": course.elective_group,
    }


def create_timetable(program_ids, course_codes, time_limit=30):
    """Generate a timetable for the selected programs/courses and save it."""
    programs, professors, rooms, courses = load_scheduling_data(program_ids, course_codes)
    entries = generate_timetable(programs, professors, rooms, courses, time_limit)
    save_timetable(program_ids, entries)
    return entries


def save_timetable(program_ids, entries):
    """Replace the saved timetable of the given programs with new entries."""
    TimetableEntry.query.filter(TimetableEntry.program_id.in_(program_ids)).delete(
        synchronize_session=False)
    for entry in entries:
        db.session.add(TimetableEntry(**entry))
    db.session.commit()


# ---------- Managing saved timetables ----------

def get_saved_timetables():
    """List the programs that have a saved timetable, with their scheduled hours."""
    saved = []
    for program in Program.query.order_by(Program.id).all():
        hours = TimetableEntry.query.filter_by(program_id=program.id).count()
        if hours > 0:
            saved.append({"program_id": program.id, "name": program.name, "hours": hours})
    return saved


def clear_timetables(program_id=None):
    """Delete the saved timetable of one program, or of all programs if no id is given."""
    query = TimetableEntry.query
    if program_id is not None:
        if db.session.get(Program, program_id) is None:
            raise NotFoundError("Program not found")
        query = query.filter_by(program_id=program_id)

    deleted = query.delete(synchronize_session=False)
    db.session.commit()
    return deleted


# ---------- Viewing timetables ----------

def describe_course(entry):
    """Course name, with the batch for batch-wise labs, e.g. 'DBMS Lab [A1]'."""
    if entry.batch:
        return f"{entry.course.name} [{entry.batch}]"
    return entry.course.name


def get_program_timetable(program_id):
    """Week grid for a program: week_timetable[day][time] = {course, professor, room} or None."""
    program = db.session.get(Program, program_id)
    if program is None:
        raise NotFoundError("Program not found")

    week = {day: {time: None for time in TIMESLOTS} for day in DAYS}
    entries = TimetableEntry.query.filter_by(program_id=program_id).all()

    for entry in entries:
        time = TIMESLOTS[entry.slot - 1]
        cell = week[entry.day][time]
        new_cell = {
            "course": describe_course(entry),
            "professor": entry.professor.name,
            "room": entry.room_no,
        }
        if cell is None:
            week[entry.day][time] = new_cell
        else:
            # Two batches can have different labs at the same time
            for key in new_cell:
                cell[key] = f"{cell[key]} / {new_cell[key]}"

    return {"program": program.name, "days": DAYS, "timeslots": TIMESLOTS, "week_timetable": week}


def get_professor_timetable(name):
    """Rows of {slot, Monday: text, Tuesday: text, ...} for one professor."""
    professor = Professor.query.filter_by(name=name).first()
    if professor is None:
        raise NotFoundError("Professor not found")

    cells = {}
    for entry in TimetableEntry.query.filter_by(professor_id=professor.id).all():
        cells[(entry.slot, entry.day)] = (
            f"{describe_course(entry)} ({entry.program.name}) - Room: {entry.room_no}"
        )

    rows = []
    for slot in range(1, len(TIMESLOTS) + 1):
        row = {"slot": slot}
        for day in DAYS:
            row[day] = cells.get((slot, day), "")
        rows.append(row)

    return {"professor_name": professor.name, "days": DAYS, "timetable": rows}


def get_room_timetable(room_no):
    """{day: [{slot, program}, ...]} for one room."""
    room = db.session.get(Room, room_no)
    if room is None:
        raise NotFoundError("Room not found")

    timetable = {}
    entries = TimetableEntry.query.filter_by(room_no=room_no).all()
    entries.sort(key=lambda e: (DAYS.index(e.day), e.slot))
    for entry in entries:
        timetable.setdefault(entry.day, []).append({
            "slot": entry.slot,
            "program": f"{entry.program.name} - {describe_course(entry)}",
        })

    return {"room_no": room_no, "timetable": timetable}
