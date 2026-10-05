"""Centralized error handling: every error is returned as JSON."""

import logging

from flask import jsonify
from werkzeug.exceptions import HTTPException

logger = logging.getLogger(__name__)


class ApiError(Exception):
    """Raise this anywhere in the app to send an error message to the client."""

    status_code = 400

    def __init__(self, message, status_code=None, details=None):
        super().__init__(message)
        self.message = message
        if status_code is not None:
            self.status_code = status_code
        self.details = details

    def to_dict(self):
        data = {"error": self.message, "message": self.message}
        if self.details:
            data["details"] = self.details
        return data


class ValidationError(ApiError):
    status_code = 400


class NotFoundError(ApiError):
    status_code = 404


class SchedulingError(ApiError):
    """The input is valid, but no timetable satisfies all constraints."""

    status_code = 422


def register_error_handlers(app):
    @app.errorhandler(ApiError)
    def handle_api_error(error):
        return jsonify(error.to_dict()), error.status_code

    @app.errorhandler(HTTPException)
    def handle_http_error(error):
        return jsonify({"error": error.description, "message": error.description}), error.code

    @app.errorhandler(Exception)
    def handle_unexpected_error(error):
        logger.exception("Unexpected error")
        message = "Internal server error"
        return jsonify({"error": message, "message": message}), 500
