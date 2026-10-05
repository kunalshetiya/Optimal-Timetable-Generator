import pytest

from timetable_app import create_app
from timetable_app.config import TestConfig
from timetable_app.models import db
from timetable_app.seed import seed_sample_data


@pytest.fixture
def app():
    """A fresh app with an empty in-memory database for every test."""
    app = create_app(TestConfig)
    with app.app_context():
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def seeded_app(app):
    """App with the sample programs, courses, rooms and users loaded."""
    seed_sample_data()
    return app


@pytest.fixture
def seeded_client(seeded_app):
    return seeded_app.test_client()


@pytest.fixture
def logged_in_client(seeded_client):
    response = seeded_client.post("/login", json={"username": "admin", "password": "admin123"})
    assert response.status_code == 200
    return seeded_client


# ---------- Helpers for scheduler tests (plain Python data, no database) ----------

def make_course(code, professor_id=1, program_id=1, hours=3, is_lab=False,
                batch_division=False, elective_group=None):
    return {
        "code": code,
        "name": f"Course {code}",
        "program_id": program_id,
        "professor_id": professor_id,
        "weekly_hours": hours,
        "is_lab": is_lab,
        "batch_division": batch_division,
        "elective_group": elective_group,
    }


def make_input():
    """A small, valid scheduling problem: one program, three professors, four rooms."""
    programs = {1: {"name": "BTech CSE", "capacity": 60, "batches": ["A1", "A2"]}}
    professors = {
        1: {"name": "Prof One", "max_hours": 20, "unavailable": []},
        2: {"name": "Prof Two", "max_hours": 20, "unavailable": []},
        3: {"name": "Prof Three", "max_hours": 20, "unavailable": []},
    }
    rooms = {
        "R1": {"capacity": 60, "type": "lecture"},
        "R2": {"capacity": 60, "type": "lecture"},
        "L1": {"capacity": 30, "type": "lab"},
        "L2": {"capacity": 30, "type": "lab"},
    }
    return programs, professors, rooms


@pytest.fixture
def scheduling_input():
    return make_input()
