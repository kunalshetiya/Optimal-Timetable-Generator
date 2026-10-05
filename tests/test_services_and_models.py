"""Tests for the database models, sample data and service functions."""

import pytest

from timetable_app import services
from timetable_app.errors import NotFoundError, ValidationError
from timetable_app.models import (db, Course, Professor, Program, Room, TimetableEntry, User)
from timetable_app.seed import seed_sample_data


def test_password_is_hashed(app):
    user = User(username="u", email="u@x.com")
    user.set_password("secret")
    assert user.password_hash != "secret"
    assert user.check_password("secret")
    assert not user.check_password("wrong")


def test_seed_creates_sample_data(seeded_app):
    assert Program.query.count() == 4
    assert Professor.query.count() == 10
    assert Room.query.count() == 8
    assert Course.query.count() == 28
    assert User.query.filter_by(username="admin").count() == 1


def test_seed_runs_only_once(seeded_app):
    seed_sample_data()
    assert Program.query.count() == 4


def test_programs_have_batches(seeded_app):
    program = db.session.get(Program, 2)
    assert [b.name for b in program.batches] == ["A1", "A2"]


def test_deleting_program_deletes_its_courses(seeded_app):
    db.session.delete(db.session.get(Program, 3))
    db.session.commit()
    assert Course.query.filter_by(program_id=3).count() == 0


def test_load_scheduling_data_returns_plain_dicts(seeded_app):
    programs, professors, rooms, courses = services.load_scheduling_data([2], ["CS101", "CSL101"])
    assert programs == {2: {"name": "BTech CSE", "capacity": 60, "batches": ["A1", "A2"]}}
    assert {c["code"] for c in courses} == {"CS101", "CSL101"}
    assert rooms["L201"]["type"] == "lab"
    assert ("Saturday", 1) in professors[1]["unavailable"]


def test_load_scheduling_data_blocks_other_programs_slots(seeded_app):
    db.session.add(TimetableEntry(program_id=1, course_code="CSBS101", professor_id=8,
                                  room_no="R101", day="Monday", slot=1))
    db.session.commit()
    _, professors, rooms, _ = services.load_scheduling_data([2], ["CS101"])
    assert ("Monday", 1) in professors[8]["unavailable"]
    assert ("Monday", 1) in rooms["R101"]["unavailable"]
    assert ("Monday", 1) not in rooms["R102"]["unavailable"]


def test_load_scheduling_data_missing_program(seeded_app):
    with pytest.raises(NotFoundError):
        services.load_scheduling_data([2, 42], ["CS101"])


def test_load_scheduling_data_course_outside_programs(seeded_app):
    with pytest.raises(ValidationError):
        services.load_scheduling_data([1], ["CS101"])


def test_save_timetable_only_replaces_selected_programs(seeded_app):
    services.save_timetable([1], [{"program_id": 1, "course_code": "CSBS101", "professor_id": 8,
                                   "room_no": "R101", "day": "Monday", "slot": 1, "batch": None}])
    services.save_timetable([2], [{"program_id": 2, "course_code": "CS101", "professor_id": 4,
                                   "room_no": "R102", "day": "Monday", "slot": 2, "batch": None}])
    services.save_timetable([2], [])
    assert TimetableEntry.query.count() == 1
    assert TimetableEntry.query.first().program_id == 1


def test_create_timetable_end_to_end(seeded_app):
    entries = services.create_timetable([4], ["AIDS103", "AIDS104", "AIDSL101"], time_limit=10)
    assert len(entries) == 3 + 3 + 4
    assert TimetableEntry.query.count() == 10
