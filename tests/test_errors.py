"""Tests for the centralized error handling."""

from timetable_app.errors import ApiError, NotFoundError, SchedulingError, ValidationError


def test_api_error_defaults_to_400():
    assert ApiError("bad").status_code == 400


def test_api_error_custom_status():
    assert ApiError("nope", 403).status_code == 403


def test_error_subclasses_have_correct_status():
    assert ValidationError("x").status_code == 400
    assert NotFoundError("x").status_code == 404
    assert SchedulingError("x").status_code == 422


def test_error_to_dict_includes_details():
    error = ApiError("bad", details={"field": "name"})
    assert error.to_dict() == {"error": "bad", "message": "bad", "details": {"field": "name"}}


def test_unknown_api_route_returns_json_404(client):
    response = client.get("/does_not_exist_api", headers={"Accept": "application/json"})
    assert response.status_code == 404
    assert "error" in response.get_json()


def test_unexpected_error_returns_json_500(app):
    @app.route("/boom")
    def boom():
        raise RuntimeError("something broke")

    response = app.test_client().get("/boom")
    assert response.status_code == 500
    assert response.get_json() == {"error": "Internal server error",
                                   "message": "Internal server error"}


def test_scheduling_error_returned_as_422(logged_in_client):
    from timetable_app.models import db, Professor
    db.session.get(Professor, 1).max_hours = 2
    db.session.commit()
    response = logged_in_client.post("/generate_timetable",
                                     json={"program_ids": [2], "course_codes": ["CS103"]})
    assert response.status_code == 422
    assert "at most 2" in response.get_json()["error"]
