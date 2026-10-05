"""Tests for the OR-Tools scheduling logic (no database involved)."""

from collections import Counter

import pytest

from conftest import make_course, make_input
from timetable_app.constants import DAYS
from timetable_app.errors import SchedulingError, ValidationError
from timetable_app.scheduler import (build_units, find_suitable_rooms, generate_timetable,
                                     possible_start_slots)


def count_by(entries, *keys):
    return Counter(tuple(e[k] for k in keys) for e in entries)


# ---------- build_units ----------

def test_theory_course_is_one_unit():
    programs, _, _ = make_input()
    units = build_units([make_course("C1", hours=3)], programs)
    assert len(units) == 1
    assert units[0]["sessions"] == 3
    assert units[0]["length"] == 1
    assert units[0]["batch"] is None


def test_lab_sessions_are_two_hours_long():
    programs, _, _ = make_input()
    units = build_units([make_course("LAB1", hours=4, is_lab=True)], programs)
    assert units[0]["length"] == 2
    assert units[0]["sessions"] == 2


def test_batch_lab_creates_one_unit_per_batch():
    programs, _, _ = make_input()
    units = build_units([make_course("LAB1", hours=2, is_lab=True, batch_division=True)], programs)
    assert [u["batch"] for u in units] == ["A1", "A2"]
    assert all(u["students"] == 30 for u in units)


def test_batch_lab_without_batches_is_for_whole_program():
    programs, _, _ = make_input()
    programs[1]["batches"] = []
    units = build_units([make_course("LAB1", hours=2, is_lab=True, batch_division=True)], programs)
    assert len(units) == 1
    assert units[0]["students"] == 60


# ---------- find_suitable_rooms ----------

def test_theory_gets_only_lecture_rooms():
    programs, _, rooms = make_input()
    unit = build_units([make_course("C1")], programs)[0]
    assert find_suitable_rooms(unit, rooms) == ["R1", "R2"]


def test_lab_gets_only_lab_rooms():
    programs, _, rooms = make_input()
    unit = build_units([make_course("L", hours=2, is_lab=True, batch_division=True)], programs)[0]
    assert find_suitable_rooms(unit, rooms) == ["L1", "L2"]


def test_small_rooms_are_excluded():
    programs, _, rooms = make_input()
    rooms["R2"]["capacity"] = 40
    unit = build_units([make_course("C1")], programs)[0]
    assert find_suitable_rooms(unit, rooms) == ["R1"]


def test_no_room_big_enough_raises_error():
    programs, _, rooms = make_input()
    # whole-program lab (60 students) but labs only hold 30
    unit = build_units([make_course("L", hours=2, is_lab=True)], programs)[0]
    with pytest.raises(SchedulingError, match="No lab room can hold 60 students"):
        find_suitable_rooms(unit, rooms)


# ---------- possible_start_slots ----------

def test_theory_can_start_in_every_slot():
    programs, professors, _ = make_input()
    unit = build_units([make_course("C1")], programs)[0]
    assert len(possible_start_slots(unit, professors[1])) == len(DAYS) * 8


def test_labs_only_start_between_breaks():
    programs, professors, _ = make_input()
    unit = build_units([make_course("L", hours=2, is_lab=True)], programs)[0]
    starts = possible_start_slots(unit, professors[1])
    assert {start for _, start in starts} == {0, 2, 4, 6}


def test_unavailable_slots_are_skipped():
    programs, professors, _ = make_input()
    professors[1]["unavailable"] = [("Monday", 1)]
    unit = build_units([make_course("C1")], programs)[0]
    starts = possible_start_slots(unit, professors[1])
    assert ("Monday", 0) not in starts
    assert ("Monday", 1) in starts


def test_lab_skipped_if_second_hour_unavailable():
    programs, professors, _ = make_input()
    professors[1]["unavailable"] = [("Monday", 2)]
    unit = build_units([make_course("L", hours=2, is_lab=True)], programs)[0]
    assert ("Monday", 0) not in possible_start_slots(unit, professors[1])


# ---------- generate_timetable ----------

def test_theory_course_gets_weekly_hours():
    programs, professors, rooms = make_input()
    entries = generate_timetable(programs, professors, rooms, [make_course("C1", hours=4)])
    assert len(entries) == 4


def test_theory_course_at_most_once_per_day():
    programs, professors, rooms = make_input()
    entries = generate_timetable(programs, professors, rooms, [make_course("C1", hours=5)])
    assert max(count_by(entries, "day").values()) == 1


def test_lab_hours_are_consecutive_and_in_one_room():
    programs, professors, rooms = make_input()
    courses = [make_course("L", hours=2, is_lab=True, batch_division=True)]
    entries = generate_timetable(programs, professors, rooms, courses)
    for batch in ("A1", "A2"):
        batch_entries = [e for e in entries if e["batch"] == batch]
        assert len(batch_entries) == 2
        assert batch_entries[0]["day"] == batch_entries[1]["day"]
        assert batch_entries[0]["room_no"] == batch_entries[1]["room_no"]
        assert batch_entries[1]["slot"] == batch_entries[0]["slot"] + 1


def test_labs_are_placed_in_lab_rooms():
    programs, professors, rooms = make_input()
    courses = [make_course("L", hours=2, is_lab=True, batch_division=True)]
    entries = generate_timetable(programs, professors, rooms, courses)
    assert all(e["room_no"].startswith("L") for e in entries)


def test_theory_is_placed_in_lecture_rooms():
    programs, professors, rooms = make_input()
    entries = generate_timetable(programs, professors, rooms, [make_course("C1")])
    assert all(e["room_no"].startswith("R") for e in entries)


def test_no_professor_double_booking():
    programs, professors, rooms = make_input()
    programs[2] = {"name": "BTech AI", "capacity": 60, "batches": []}
    courses = [make_course("C1", professor_id=1, hours=6),
               make_course("C2", professor_id=1, program_id=2, hours=6)]
    entries = generate_timetable(programs, professors, rooms, courses)
    assert max(count_by(entries, "professor_id", "day", "slot").values()) == 1


def test_no_room_double_booking():
    programs, professors, rooms = make_input()
    del rooms["R2"]
    programs[2] = {"name": "BTech AI", "capacity": 60, "batches": []}
    courses = [make_course("C1", professor_id=1, hours=6),
               make_course("C2", professor_id=2, program_id=2, hours=6)]
    entries = generate_timetable(programs, professors, rooms, courses)
    assert max(count_by(entries, "room_no", "day", "slot").values()) == 1


def test_no_program_double_booking():
    programs, professors, rooms = make_input()
    courses = [make_course("C1", professor_id=1, hours=6),
               make_course("C2", professor_id=2, hours=6),
               make_course("C3", professor_id=3, hours=6)]
    entries = generate_timetable(programs, professors, rooms, courses)
    assert max(count_by(entries, "program_id", "day", "slot").values()) == 1


def test_batches_can_have_different_labs_at_same_time():
    programs, professors, rooms = make_input()
    courses = [make_course("L1", professor_id=1, hours=2, is_lab=True, batch_division=True),
               make_course("L2", professor_id=2, hours=2, is_lab=True, batch_division=True)]
    entries = generate_timetable(programs, professors, rooms, courses)
    # each batch is in at most one class at a time
    assert max(count_by(entries, "batch", "day", "slot").values()) == 1
    assert len(entries) == 8


def test_batch_lab_does_not_clash_with_theory():
    programs, professors, rooms = make_input()
    courses = [make_course("C1", professor_id=1, hours=6),
               make_course("L1", professor_id=2, hours=2, is_lab=True, batch_division=True)]
    entries = generate_timetable(programs, professors, rooms, courses)
    theory_times = {(e["day"], e["slot"]) for e in entries if e["course_code"] == "C1"}
    lab_times = {(e["day"], e["slot"]) for e in entries if e["course_code"] == "L1"}
    assert not theory_times & lab_times


def test_professor_unavailability_is_respected():
    programs, professors, rooms = make_input()
    professors[1]["unavailable"] = [(day, slot) for day in DAYS[:5] for slot in range(1, 9)]
    entries = generate_timetable(programs, professors, rooms, [make_course("C1", hours=1)])
    assert entries[0]["day"] == "Saturday"


def test_room_unavailability_is_respected():
    programs, professors, rooms = make_input()
    del rooms["R2"]
    rooms["R1"]["unavailable"] = [(day, slot) for day in DAYS for slot in range(1, 8)]
    entries = generate_timetable(programs, professors, rooms, [make_course("C1", hours=2)])
    assert all(e["slot"] == 8 for e in entries)


def test_electives_in_same_group_run_in_parallel():
    programs, professors, rooms = make_input()
    courses = [make_course("E1", professor_id=1, elective_group="G1"),
               make_course("E2", professor_id=2, elective_group="G1")]
    entries = generate_timetable(programs, professors, rooms, courses)
    times_e1 = {(e["day"], e["slot"]) for e in entries if e["course_code"] == "E1"}
    times_e2 = {(e["day"], e["slot"]) for e in entries if e["course_code"] == "E2"}
    assert times_e1 == times_e2
    assert len(times_e1) == 3


def test_parallel_electives_use_different_rooms():
    programs, professors, rooms = make_input()
    courses = [make_course("E1", professor_id=1, elective_group="G1"),
               make_course("E2", professor_id=2, elective_group="G1")]
    entries = generate_timetable(programs, professors, rooms, courses)
    assert max(count_by(entries, "room_no", "day", "slot").values()) == 1


def test_electives_do_not_clash_with_core_courses():
    programs, professors, rooms = make_input()
    courses = [make_course("E1", professor_id=1, elective_group="G1"),
               make_course("E2", professor_id=2, elective_group="G1"),
               make_course("C1", professor_id=3, hours=6)]
    entries = generate_timetable(programs, professors, rooms, courses)
    core = {(e["day"], e["slot"]) for e in entries if e["course_code"] == "C1"}
    electives = {(e["day"], e["slot"]) for e in entries if e["course_code"] in ("E1", "E2")}
    assert not core & electives


def test_professor_weekly_limit_is_respected():
    programs, professors, rooms = make_input()
    professors[1]["max_hours"] = 4
    entries = generate_timetable(programs, professors, rooms, [make_course("C1", hours=4)])
    assert len(entries) == 4


def test_entries_are_sorted_by_day_and_slot():
    programs, professors, rooms = make_input()
    entries = generate_timetable(programs, professors, rooms, [make_course("C1", hours=5)])
    keys = [(DAYS.index(e["day"]), e["slot"]) for e in entries]
    assert keys == sorted(keys)


def test_impossible_timetable_raises_error():
    programs, professors, rooms = make_input()
    # The professor is free only in the last slot of each day (6 hours a week)
    # but has to teach 12 hours
    professors[1]["unavailable"] = [(day, slot) for day in DAYS for slot in range(1, 8)]
    courses = [make_course("C1", hours=6), make_course("C2", hours=6)]
    with pytest.raises(SchedulingError, match="No timetable satisfies"):
        generate_timetable(programs, professors, rooms, courses)


def test_professor_with_no_free_time_raises_error():
    programs, professors, rooms = make_input()
    professors[1]["unavailable"] = [(day, slot) for day in DAYS for slot in range(1, 9)]
    with pytest.raises(SchedulingError, match="no free time slot"):
        generate_timetable(programs, professors, rooms, [make_course("C1")])


def test_invalid_input_is_rejected_before_solving():
    programs, professors, rooms = make_input()
    with pytest.raises(ValidationError):
        generate_timetable(programs, professors, rooms, [])
