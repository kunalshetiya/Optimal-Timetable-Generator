"""Tests for the lookup endpoints used by the dashboard and timetable pages."""


def test_get_programs(seeded_client):
    response = seeded_client.get("/get_programs")
    assert response.status_code == 200
    programs = response.get_json()
    assert len(programs) == 4
    assert programs[0] == {"program_id": 1, "name": "BTech CSBS"}


def test_get_programs_empty_database(client):
    assert client.get("/get_programs").get_json() == []


def test_get_courses_for_one_program(seeded_client):
    response = seeded_client.post("/get_courses", json={"program_ids": [3]})
    assert response.status_code == 200
    codes = [c["course_code"] for c in response.get_json()]
    assert codes == ["CSF101", "CSF102", "CSFL101"]


def test_get_courses_for_many_programs(seeded_client):
    response = seeded_client.post("/get_courses", json={"program_ids": ["1", "3"]})
    programs = {c["program"] for c in response.get_json()}
    assert programs == {"BTech CSBS", "BTech CSF"}


def test_get_courses_shows_lab_and_elective_info(seeded_client):
    courses = seeded_client.post("/get_courses", json={"program_ids": [2]}).get_json()
    by_code = {c["course_code"]: c for c in courses}
    assert by_code["CSL101"]["is_lab"] is True
    assert by_code["CS108"]["elective_group"] == "CSE-E1"
    assert by_code["CS101"]["elective_group"] is None


def test_get_courses_unknown_program_returns_empty_list(seeded_client):
    response = seeded_client.post("/get_courses", json={"program_ids": [99]})
    assert response.get_json() == []


def test_get_courses_requires_program_ids(seeded_client):
    response = seeded_client.post("/get_courses", json={})
    assert response.status_code == 400
    assert "program_ids" in response.get_json()["error"]


def test_get_courses_rejects_bad_ids(seeded_client):
    response = seeded_client.post("/get_courses", json={"program_ids": ["abc"]})
    assert response.status_code == 400


def test_get_professors(seeded_client):
    professors = seeded_client.get("/get_professors").get_json()
    assert len(professors) == 10
    assert {"prof_id", "name"} <= set(professors[0])


def test_get_rooms(seeded_client):
    rooms = seeded_client.get("/get_rooms").get_json()
    assert len(rooms) == 8
    assert {r["type"] for r in rooms} == {"lab", "lecture"}


def test_get_programs_wrong_method(seeded_client):
    response = seeded_client.post("/get_programs")
    assert response.status_code == 405
    assert "error" in response.get_json()
