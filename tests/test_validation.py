"""Tests for the input validation helpers."""

import pytest

from conftest import make_course, make_input
from timetable_app.errors import SchedulingError, ValidationError
from timetable_app.validation import (check_scheduling_input, get_json_body, require_id_list,
                                      require_string, require_string_list, validate_day,
                                      validate_email, validate_slot)


# ---------- get_json_body ----------

def test_json_body_is_returned(app):
    with app.test_request_context(json={"a": 1}):
        from flask import request
        assert get_json_body(request) == {"a": 1}


@pytest.mark.parametrize("body", ["[1, 2]", "not json", ""])
def test_json_body_must_be_an_object(app, body):
    with app.test_request_context(data=body, content_type="application/json"):
        from flask import request
        with pytest.raises(ValidationError, match="JSON object"):
            get_json_body(request)


# ---------- require_string ----------

def test_require_string_strips_spaces():
    assert require_string({"name": "  admin "}, "name") == "admin"


@pytest.mark.parametrize("value", [None, "", "   ", 123, ["a"]])
def test_require_string_rejects_bad_values(value):
    with pytest.raises(ValidationError, match="'name' is required"):
        require_string({"name": value}, "name")


# ---------- require_id_list ----------

def test_id_list_accepts_numbers_and_number_strings():
    assert require_id_list({"ids": [1, "2", 3]}, "ids") == [1, 2, 3]


def test_id_list_removes_duplicates():
    assert require_id_list({"ids": [1, 1, "1", 2]}, "ids") == [1, 2]


@pytest.mark.parametrize("value", [None, [], "1,2", 5])
def test_id_list_must_be_non_empty_list(value):
    with pytest.raises(ValidationError, match="non-empty list"):
        require_id_list({"ids": value}, "ids")


@pytest.mark.parametrize("value", [["abc"], [None], [True], [{"id": 1}]])
def test_id_list_must_contain_numbers(value):
    with pytest.raises(ValidationError, match="only numbers"):
        require_id_list({"ids": value}, "ids")


# ---------- require_string_list ----------

def test_string_list_is_cleaned():
    assert require_string_list({"codes": [" CS101", "CS101", "CS102"]}, "codes") == ["CS101", "CS102"]


@pytest.mark.parametrize("value", [None, [], "CS101"])
def test_string_list_must_be_non_empty_list(value):
    with pytest.raises(ValidationError, match="non-empty list"):
        require_string_list({"codes": value}, "codes")


@pytest.mark.parametrize("value", [[1], [""], ["CS101", None]])
def test_string_list_must_contain_text(value):
    with pytest.raises(ValidationError, match="only text"):
        require_string_list({"codes": value}, "codes")


# ---------- email, day, slot ----------

@pytest.mark.parametrize("email", ["a@b.com", "admin@university.edu", " x.y@z.org "])
def test_valid_emails(email):
    assert validate_email(email) == email.strip()


@pytest.mark.parametrize("email", [None, "", "abc", "a@b", "a b@c.com", "@b.com"])
def test_invalid_emails(email):
    with pytest.raises(ValidationError):
        validate_email(email)


def test_valid_day():
    assert validate_day("Monday") == "Monday"


@pytest.mark.parametrize("day", ["Sunday", "monday", ""])
def test_invalid_day(day):
    with pytest.raises(ValidationError):
        validate_day(day)


@pytest.mark.parametrize("slot", [1, 8])
def test_valid_slot(slot):
    assert validate_slot(slot) == slot


@pytest.mark.parametrize("slot", [0, 9, "3", True, None])
def test_invalid_slot(slot):
    with pytest.raises(ValidationError):
        validate_slot(slot)


# ---------- check_scheduling_input ----------

def test_valid_scheduling_input_passes():
    programs, professors, rooms = make_input()
    check_scheduling_input(programs, professors, rooms, [make_course("C1")])


def test_no_courses_is_rejected():
    programs, professors, rooms = make_input()
    with pytest.raises(ValidationError, match="at least one course"):
        check_scheduling_input(programs, professors, rooms, [])


def test_no_rooms_is_rejected():
    programs, professors, _ = make_input()
    with pytest.raises(ValidationError, match="No rooms"):
        check_scheduling_input(programs, professors, {}, [make_course("C1")])


def test_invalid_room_type_is_rejected():
    programs, professors, rooms = make_input()
    rooms["X1"] = {"capacity": 10, "type": "hall"}
    with pytest.raises(ValidationError, match="'lecture' or 'lab'"):
        check_scheduling_input(programs, professors, rooms, [make_course("C1")])


def test_zero_room_capacity_is_rejected():
    programs, professors, rooms = make_input()
    rooms["R1"]["capacity"] = 0
    with pytest.raises(ValidationError, match="positive capacity"):
        check_scheduling_input(programs, professors, rooms, [make_course("C1")])


def test_zero_program_capacity_is_rejected():
    programs, professors, rooms = make_input()
    programs[1]["capacity"] = 0
    with pytest.raises(ValidationError, match="positive capacity"):
        check_scheduling_input(programs, professors, rooms, [make_course("C1")])


def test_invalid_unavailability_is_rejected():
    programs, professors, rooms = make_input()
    professors[1]["unavailable"] = [("Sunday", 1)]
    with pytest.raises(ValidationError, match="not a valid day"):
        check_scheduling_input(programs, professors, rooms, [make_course("C1")])


def test_course_with_unknown_program_is_rejected():
    programs, professors, rooms = make_input()
    with pytest.raises(ValidationError, match="unknown program"):
        check_scheduling_input(programs, professors, rooms, [make_course("C1", program_id=99)])


def test_course_without_professor_is_rejected():
    programs, professors, rooms = make_input()
    with pytest.raises(ValidationError, match="no professor"):
        check_scheduling_input(programs, professors, rooms, [make_course("C1", professor_id=None)])


def test_course_with_unknown_professor_is_rejected():
    programs, professors, rooms = make_input()
    with pytest.raises(ValidationError, match="unknown professor"):
        check_scheduling_input(programs, professors, rooms, [make_course("C1", professor_id=99)])


@pytest.mark.parametrize("hours, is_lab", [(0, False), (7, False), (0, True), (14, True)])
def test_invalid_weekly_hours_are_rejected(hours, is_lab):
    programs, professors, rooms = make_input()
    with pytest.raises(ValidationError, match="weekly hours"):
        check_scheduling_input(programs, professors, rooms,
                               [make_course("C1", hours=hours, is_lab=is_lab)])


def test_lab_with_odd_hours_is_rejected():
    programs, professors, rooms = make_input()
    with pytest.raises(ValidationError, match="even number"):
        check_scheduling_input(programs, professors, rooms, [make_course("L1", hours=3, is_lab=True)])


def test_lab_cannot_be_elective():
    programs, professors, rooms = make_input()
    course = make_course("L1", hours=2, is_lab=True, elective_group="G1")
    with pytest.raises(ValidationError, match="cannot be an elective"):
        check_scheduling_input(programs, professors, rooms, [course])


def test_electives_need_same_hours():
    programs, professors, rooms = make_input()
    courses = [make_course("E1", professor_id=1, hours=3, elective_group="G1"),
               make_course("E2", professor_id=2, hours=4, elective_group="G1")]
    with pytest.raises(ValidationError, match="same weekly hours"):
        check_scheduling_input(programs, professors, rooms, courses)


def test_electives_need_different_professors():
    programs, professors, rooms = make_input()
    courses = [make_course("E1", professor_id=1, elective_group="G1"),
               make_course("E2", professor_id=1, elective_group="G1")]
    with pytest.raises(ValidationError, match="different professors"):
        check_scheduling_input(programs, professors, rooms, courses)


def test_professor_overload_is_rejected():
    programs, professors, rooms = make_input()
    professors[1]["max_hours"] = 5
    courses = [make_course("C1", hours=3), make_course("C2", hours=3)]
    with pytest.raises(SchedulingError, match="at most 5"):
        check_scheduling_input(programs, professors, rooms, courses)


def test_batch_lab_hours_count_once_per_batch():
    programs, professors, rooms = make_input()
    professors[1]["max_hours"] = 3
    # 2 hours x 2 batches = 4 hours > 3
    courses = [make_course("L1", hours=2, is_lab=True, batch_division=True)]
    with pytest.raises(SchedulingError, match="would need 4 hours"):
        check_scheduling_input(programs, professors, rooms, courses)
