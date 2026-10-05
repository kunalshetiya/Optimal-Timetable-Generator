"""Reusable input validation helpers. They raise ValidationError on bad input."""

import re
from collections import defaultdict

from .constants import DAYS, SLOTS_PER_DAY
from .errors import ValidationError, SchedulingError

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


# ---------- Request validation ----------

def get_json_body(request):
    """Return the JSON body of a request as a dict."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ValidationError("Request body must be a JSON object")
    return data


def require_string(data, field):
    """Return a non-empty, stripped string field."""
    value = data.get(field)
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"'{field}' is required")
    return value.strip()


def require_id_list(data, field):
    """Return a non-empty list of integer ids (accepts "1" or 1)."""
    values = data.get(field)
    if not isinstance(values, list) or not values:
        raise ValidationError(f"'{field}' must be a non-empty list")

    ids = []
    for value in values:
        if isinstance(value, bool):
            raise ValidationError(f"'{field}' must contain only numbers")
        try:
            ids.append(int(value))
        except (TypeError, ValueError):
            raise ValidationError(f"'{field}' must contain only numbers")
    return list(dict.fromkeys(ids))  # remove duplicates, keep order


def require_string_list(data, field):
    """Return a non-empty list of non-empty strings."""
    values = data.get(field)
    if not isinstance(values, list) or not values:
        raise ValidationError(f"'{field}' must be a non-empty list")
    if not all(isinstance(v, str) and v.strip() for v in values):
        raise ValidationError(f"'{field}' must contain only text values")
    return list(dict.fromkeys(v.strip() for v in values))


def validate_email(email):
    if not isinstance(email, str) or not EMAIL_PATTERN.match(email.strip()):
        raise ValidationError("A valid email address is required")
    return email.strip()


def validate_day(day):
    if day not in DAYS:
        raise ValidationError(f"'{day}' is not a valid day")
    return day


def validate_slot(slot):
    if isinstance(slot, bool) or not isinstance(slot, int) or not 1 <= slot <= SLOTS_PER_DAY:
        raise ValidationError(f"Slot must be a number from 1 to {SLOTS_PER_DAY}")
    return slot


# ---------- Scheduling data validation ----------

def check_scheduling_input(programs, professors, rooms, courses):
    """
    Check the data given to the scheduler before building the model.
    Gives clear error messages instead of a generic "no solution found".
    """
    if not courses:
        raise ValidationError("Select at least one course")
    if not rooms:
        raise ValidationError("No rooms available")

    for room_no, room in rooms.items():
        if room["type"] not in ("lecture", "lab"):
            raise ValidationError(f"Room {room_no} must be of type 'lecture' or 'lab'")
        if room["capacity"] <= 0:
            raise ValidationError(f"Room {room_no} must have a positive capacity")

    for program_id, program in programs.items():
        if program["capacity"] <= 0:
            raise ValidationError(f"Program {program['name']} must have a positive capacity")

    for professor_id, professor in professors.items():
        for day, slot in professor.get("unavailable", []):
            validate_day(day)
            validate_slot(slot)

    for course in courses:
        code = course["code"]
        if course["program_id"] not in programs:
            raise ValidationError(f"Course {code} belongs to an unknown program")
        if course["professor_id"] is None:
            raise ValidationError(f"Course {code} has no professor assigned")
        if course["professor_id"] not in professors:
            raise ValidationError(f"Course {code} has an unknown professor")

        hours = course["weekly_hours"]
        if not 1 <= hours <= len(DAYS) * (2 if course["is_lab"] else 1):
            raise ValidationError(f"Course {code} has an invalid number of weekly hours")
        if course["is_lab"] and hours % 2 != 0:
            raise ValidationError(f"Lab course {code} must have an even number of weekly hours")
        if course["is_lab"] and course.get("elective_group"):
            raise ValidationError(f"Lab course {code} cannot be an elective")

    _check_elective_groups(courses)
    _check_professor_workload(programs, professors, courses)


def _check_elective_groups(courses):
    """Electives in one group run in parallel, so they need the same hours and different professors."""
    groups = defaultdict(list)
    for course in courses:
        if course.get("elective_group"):
            groups[(course["program_id"], course["elective_group"])].append(course)

    for (_, group), group_courses in groups.items():
        if len({c["weekly_hours"] for c in group_courses}) > 1:
            raise ValidationError(f"Electives in group {group} must have the same weekly hours")
        professor_ids = [c["professor_id"] for c in group_courses]
        if len(set(professor_ids)) < len(professor_ids):
            raise ValidationError(f"Electives in group {group} must have different professors")


def _check_professor_workload(programs, professors, courses):
    """A professor's total required hours must fit in their weekly limit."""
    hours = defaultdict(int)
    for course in courses:
        program = programs[course["program_id"]]
        times = 1
        if course["is_lab"] and course["batch_division"] and program["batches"]:
            times = len(program["batches"])  # the lab is taught once per batch
        hours[course["professor_id"]] += course["weekly_hours"] * times

    for professor_id, total in hours.items():
        professor = professors[professor_id]
        if total > professor["max_hours"]:
            raise SchedulingError(
                f"{professor['name']} would need {total} hours per week "
                f"but can teach at most {professor['max_hours']}"
            )
