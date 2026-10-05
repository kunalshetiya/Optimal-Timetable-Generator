"""End-to-end tests: generate a timetable through the API and view it."""

from collections import Counter

import pytest

from timetable_app.models import TimetableEntry

CSE_COURSES = ["CS101", "CS102", "CS103", "CS104", "CS105", "CS106", "CS107",
               "CS108", "CS109", "CS110", "CSL101", "CSL102"]


def generate(client, program_ids, course_codes):
    return client.post("/generate_timetable",
                       json={"program_ids": program_ids, "course_codes": course_codes})


@pytest.fixture
def cse_generated(logged_in_client):
    response = generate(logged_in_client, [2], CSE_COURSES)
    assert response.status_code == 200
    return logged_in_client


def test_generate_success_message(logged_in_client):
    response = generate(logged_in_client, [2], ["CS101", "CS102"])
    assert response.status_code == 200
    assert response.get_json() == {"message": "Timetable generated successfully!", "entries": 6}


def test_generate_saves_entries(cse_generated):
    # 8 courses x 3h + CS104 4h ... = 31 theory hours + 2 labs x 2 batches x 2h = 39
    assert TimetableEntry.query.count() == 39


def test_generate_replaces_old_timetable(cse_generated):
    generate(cse_generated, [2], ["CS101"])
    assert TimetableEntry.query.count() == 3


def test_saved_timetable_has_no_conflicts(logged_in_client):
    all_codes = [c["course_code"] for c in
                 logged_in_client.post("/get_courses", json={"program_ids": [1, 2, 3, 4]}).get_json()]
    assert generate(logged_in_client, [1, 2, 3, 4], all_codes).status_code == 200

    entries = TimetableEntry.query.all()
    rooms = Counter((e.room_no, e.day, e.slot) for e in entries)
    profs = Counter((e.professor_id, e.day, e.slot) for e in entries)
    assert max(rooms.values()) == 1
    assert max(profs.values()) == 1


def test_professor_unavailability_from_database(cse_generated):
    # Dr. Rajesh Kumar (id 1) is unavailable on Saturdays in the sample data
    saturday = TimetableEntry.query.filter_by(professor_id=1, day="Saturday").count()
    assert saturday == 0


def test_second_program_does_not_clash_with_first(cse_generated):
    # CSBS shares professors and rooms with CSE; generating it separately must respect CSE's slots
    csbs = ["CSBS101", "CSBS102", "CSBS103", "CSBS104", "CSBS105", "CSBS106", "CSBSL101"]
    assert generate(cse_generated, [1], csbs).status_code == 200

    entries = TimetableEntry.query.all()
    assert max(Counter((e.room_no, e.day, e.slot) for e in entries).values()) == 1
    assert max(Counter((e.professor_id, e.day, e.slot) for e in entries).values()) == 1


@pytest.mark.parametrize("body", [
    {},
    {"program_ids": [2]},
    {"course_codes": ["CS101"]},
    {"program_ids": [], "course_codes": ["CS101"]},
    {"program_ids": [2], "course_codes": []},
    {"program_ids": "2", "course_codes": ["CS101"]},
])
def test_generate_rejects_missing_input(logged_in_client, body):
    response = logged_in_client.post("/generate_timetable", json=body)
    assert response.status_code == 400


def test_generate_unknown_program(logged_in_client):
    response = generate(logged_in_client, [99], ["CS101"])
    assert response.status_code == 404
    assert "Program" in response.get_json()["error"]


def test_generate_unknown_course(logged_in_client):
    response = generate(logged_in_client, [2], ["NOPE1"])
    assert response.status_code == 404
    assert "NOPE1" in response.get_json()["error"]


def test_generate_course_from_other_program(logged_in_client):
    response = generate(logged_in_client, [2], ["CSF101"])
    assert response.status_code == 400
    assert "does not belong" in response.get_json()["error"]


def test_view_program_timetable(cse_generated):
    response = cse_generated.get("/view_timetable/2")
    assert response.status_code == 200
    data = response.get_json()
    assert data["days"][0] == "Monday"
    assert len(data["timeslots"]) == 8
    cells = [cell for day in data["week_timetable"].values() for cell in day.values() if cell]
    assert any("Lab [A1]" in cell["course"] for cell in cells)


def test_view_program_timetable_shows_parallel_electives(cse_generated):
    data = cse_generated.get("/view_timetable/2").get_json()
    cells = [cell for day in data["week_timetable"].values() for cell in day.values() if cell]
    assert any(cell["course"] == "Cyber Security / Cloud Computing" for cell in cells)


def test_view_program_timetable_before_generation(seeded_client):
    data = seeded_client.get("/view_timetable/1").get_json()
    assert all(cell is None for day in data["week_timetable"].values() for cell in day.values())


def test_view_unknown_program_timetable(seeded_client):
    response = seeded_client.get("/view_timetable/99")
    assert response.status_code == 404
    assert response.get_json()["message"] == "Program not found"


def test_view_professor_timetable(cse_generated):
    response = cse_generated.get("/view_professor_timetable/Dr. Rajesh Kumar")
    assert response.status_code == 200
    data = response.get_json()
    assert len(data["timetable"]) == 8
    texts = [row[day] for row in data["timetable"] for day in data["days"] if row[day]]
    assert len(texts) == 7  # CS103 (3h) + CS104 (4h)
    assert all("BTech CSE" in text for text in texts)


def test_view_unknown_professor_timetable(seeded_client):
    response = seeded_client.get("/view_professor_timetable/Nobody")
    assert response.status_code == 404


def test_view_room_timetable(cse_generated):
    lab_rooms = {e.room_no for e in TimetableEntry.query.filter_by(batch="A1").all()}
    room_no = sorted(lab_rooms)[0]
    data = cse_generated.get(f"/view_room_timetable/{room_no}").get_json()
    assert data["room_no"] == room_no
    entries = [e for day in data["timetable"].values() for e in day]
    assert entries and all("BTech CSE" in e["program"] for e in entries)


def test_saved_timetables_empty(seeded_client):
    assert seeded_client.get("/saved_timetables").get_json() == []


def test_saved_timetables_lists_generated_programs(cse_generated):
    saved = cse_generated.get("/saved_timetables").get_json()
    assert saved == [{"program_id": 2, "name": "BTech CSE", "hours": 39}]


def test_clear_one_program_timetable(cse_generated):
    generate(cse_generated, [3], ["CSF101"])
    response = cse_generated.delete("/saved_timetables/2")
    assert response.status_code == 200
    assert response.get_json()["deleted"] == 39
    assert [t["program_id"] for t in cse_generated.get("/saved_timetables").get_json()] == [3]


def test_clear_all_timetables(cse_generated):
    generate(cse_generated, [3], ["CSF101"])
    response = cse_generated.delete("/saved_timetables")
    assert response.status_code == 200
    assert TimetableEntry.query.count() == 0


def test_clear_unknown_program_timetable(logged_in_client):
    response = logged_in_client.delete("/saved_timetables/99")
    assert response.status_code == 404


@pytest.mark.parametrize("url", ["/saved_timetables", "/saved_timetables/2"])
def test_clear_requires_login(seeded_client, url):
    response = seeded_client.delete(url)
    assert response.status_code == 401


def test_view_unknown_room_timetable(seeded_client):
    response = seeded_client.get("/view_room_timetable/X999")
    assert response.status_code == 404
