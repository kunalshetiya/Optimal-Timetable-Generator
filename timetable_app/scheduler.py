"""
Timetable generation with Google OR-Tools (CP-SAT solver).

The solver works on plain Python data (no database code here), which keeps
it easy to test. Input format:

    programs   = {program_id: {"name": str, "capacity": int, "batches": [str, ...]}}
    professors = {professor_id: {"name": str, "max_hours": int,
                                 "unavailable": [(day, slot), ...]}}   # slot is 1..8
    rooms      = {room_no: {"capacity": int, "type": "lecture" | "lab",
                            "unavailable": [(day, slot), ...]}}       # optional
    courses    = [{"code", "name", "program_id", "professor_id", "weekly_hours",
                   "is_lab", "batch_division", "elective_group"}, ...]

Constraints handled:
  * every course gets its weekly hours (labs as 2-hour back-to-back sessions)
  * a course is taught at most once per day (spreads lectures over the week)
  * no room, professor, program or batch is double booked
  * lectures go to lecture rooms, labs go to lab rooms, and the room must be
    big enough for the class (or for one batch for batch-wise labs)
  * professors are never scheduled when they are unavailable
  * professors never teach more than their max weekly hours
  * electives in the same group run in parallel (students choose one)
"""

import math
from collections import defaultdict

from ortools.sat.python import cp_model

from .constants import DAYS, SLOTS_PER_DAY, LAB_LENGTH, LAB_START_SLOTS
from .errors import SchedulingError
from .validation import check_scheduling_input


def build_units(courses, programs):
    """
    Turn courses into "units" that need to be scheduled.

    A unit is a course taught to the whole program, or - for batch-wise
    labs - a course taught to a single batch.
    """
    units = []
    for course in courses:
        program = programs[course["program_id"]]
        length = LAB_LENGTH if course["is_lab"] else 1
        sessions = course["weekly_hours"] // length

        if course["is_lab"] and course["batch_division"] and program["batches"]:
            batch_size = math.ceil(program["capacity"] / len(program["batches"]))
            for batch in program["batches"]:
                units.append({"course": course, "batch": batch, "students": batch_size,
                              "length": length, "sessions": sessions})
        else:
            units.append({"course": course, "batch": None, "students": program["capacity"],
                          "length": length, "sessions": sessions})
    return units


def find_suitable_rooms(unit, rooms):
    """Rooms of the right type that are big enough for the unit."""
    wanted_type = "lab" if unit["course"]["is_lab"] else "lecture"
    suitable = [room_no for room_no, room in rooms.items()
                if room["type"] == wanted_type and room["capacity"] >= unit["students"]]
    if not suitable:
        raise SchedulingError(
            f"No {wanted_type} room can hold {unit['students']} students "
            f"for course {unit['course']['code']}"
        )
    return sorted(suitable)


def possible_start_slots(unit, professor):
    """All (day, start_slot) pairs where the professor is free for the whole session."""
    if unit["course"]["is_lab"]:
        start_slots = LAB_START_SLOTS
    else:
        start_slots = range(SLOTS_PER_DAY)

    # Unavailability is stored with 1-based slots, the solver uses 0-based
    blocked = {(day, slot - 1) for day, slot in professor.get("unavailable", [])}

    starts = []
    for day in DAYS:
        for start in start_slots:
            covered = range(start, start + unit["length"])
            if all((day, slot) not in blocked for slot in covered):
                starts.append((day, start))
    return starts


def generate_timetable(programs, professors, rooms, courses, time_limit=30):
    """
    Build and solve the scheduling model.

    Returns a list of timetable entries (one per scheduled hour):
        {"program_id", "course_code", "professor_id", "room_no", "day", "slot", "batch"}
    Raises SchedulingError if no valid timetable exists.
    """
    check_scheduling_input(programs, professors, rooms, courses)

    model = cp_model.CpModel()
    units = build_units(courses, programs)

    # choices[i] = list of (variable, day, start, room) for unit i
    choices = defaultdict(list)
    # Who / what is busy at a given (day, slot)
    room_busy = defaultdict(list)
    professor_busy = defaultdict(list)
    unit_busy = defaultdict(list)

    # Room slots that are already taken (e.g. by another program's saved timetable)
    blocked_rooms = {room_no: {(day, slot - 1) for day, slot in room.get("unavailable", [])}
                     for room_no, room in rooms.items()}

    for i, unit in enumerate(units):
        course = unit["course"]
        professor_id = course["professor_id"]
        suitable_rooms = find_suitable_rooms(unit, rooms)
        starts = possible_start_slots(unit, professors[professor_id])

        for day, start in starts:
            covered = range(start, start + unit["length"])
            for room_no in suitable_rooms:
                if any((day, slot) in blocked_rooms[room_no] for slot in covered):
                    continue
                var = model.NewBoolVar(f"{course['code']}_{unit['batch']}_{day}_{start}_{room_no}")
                choices[i].append((var, day, start, room_no))
                for slot in covered:
                    room_busy[(room_no, day, slot)].append(var)
                    professor_busy[(professor_id, day, slot)].append(var)
                    unit_busy[(i, day, slot)].append(var)

    # 1. Each unit gets exactly the required number of sessions
    for i, unit in enumerate(units):
        if not choices[i]:
            raise SchedulingError(
                f"Course {unit['course']['code']} has no free time slot with a free room and professor"
            )
        model.Add(sum(var for var, _, _, _ in choices[i]) == unit["sessions"])

    # 2. At most one session of a unit per day
    for i in range(len(units)):
        for day in DAYS:
            model.Add(sum(var for var, d, _, _ in choices[i] if d == day) <= 1)

    # 3. A room hosts at most one class at a time
    for variables in room_busy.values():
        model.Add(sum(variables) <= 1)

    # 4. A professor teaches at most one class at a time
    for variables in professor_busy.values():
        model.Add(sum(variables) <= 1)

    # 5. A professor does not exceed their weekly hour limit
    for professor_id, professor in professors.items():
        hours = [var * units[i]["length"]
                 for i in range(len(units))
                 if units[i]["course"]["professor_id"] == professor_id
                 for var, _, _, _ in choices[i]]
        if hours:
            model.Add(sum(hours) <= professor["max_hours"])

    # 6. Electives in the same group run at the same time
    elective_groups = defaultdict(list)
    for i, unit in enumerate(units):
        group = unit["course"].get("elective_group")
        if group:
            elective_groups[(unit["course"]["program_id"], group)].append(i)

    for group_units in elective_groups.values():
        first = group_units[0]
        for other in group_units[1:]:
            for day in DAYS:
                for slot in range(SLOTS_PER_DAY):
                    model.Add(sum(unit_busy[(other, day, slot)]) ==
                              sum(unit_busy[(first, day, slot)]))

    # 7. A program (and each of its batches) attends one class at a time.
    #    An elective group only counts once, because students attend just one elective.
    for program_id, program in programs.items():
        whole_program_units = []
        batch_units = defaultdict(list)
        counted_groups = set()

        for i, unit in enumerate(units):
            course = unit["course"]
            if course["program_id"] != program_id:
                continue
            group = course.get("elective_group")
            if unit["batch"]:
                batch_units[unit["batch"]].append(i)
            elif group:
                if group not in counted_groups:
                    counted_groups.add(group)
                    whole_program_units.append(i)
            else:
                whole_program_units.append(i)

        batches = program["batches"] or [None]
        for day in DAYS:
            for slot in range(SLOTS_PER_DAY):
                for batch in batches:
                    busy = []
                    for i in whole_program_units + batch_units.get(batch, []):
                        busy.extend(unit_busy[(i, day, slot)])
                    if busy:
                        model.Add(sum(busy) <= 1)

    # Solve
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = time_limit
    solver.parameters.num_workers = 8
    status = solver.Solve(model)

    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        raise SchedulingError(
            "No timetable satisfies all constraints. Try selecting fewer courses, "
            "adding rooms or giving professors more free time."
        )

    # Read the solution
    entries = []
    for i, unit in enumerate(units):
        course = unit["course"]
        for var, day, start, room_no in choices[i]:
            if solver.Value(var):
                for slot in range(start, start + unit["length"]):
                    entries.append({
                        "program_id": course["program_id"],
                        "course_code": course["code"],
                        "professor_id": course["professor_id"],
                        "room_no": room_no,
                        "day": day,
                        "slot": slot + 1,  # store as 1..8
                        "batch": unit["batch"],
                    })

    entries.sort(key=lambda e: (e["program_id"], DAYS.index(e["day"]), e["slot"], e["batch"] or ""))
    return entries
