import os


class Config:
    """Default settings. Values can be overridden with environment variables."""

    SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-key")

    # PostgreSQL is used in Docker (see docker-compose.yml).
    # When DATABASE_URL is not set we fall back to a local SQLite file,
    # so the app can also run on a laptop without any database server.
    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL", "sqlite:///timetable.db")
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # How long the OR-Tools solver may search for a timetable (seconds)
    SOLVER_TIME_LIMIT = int(os.getenv("SOLVER_TIME_LIMIT", "30"))

    # Load sample programs, courses, rooms and users on first start
    SEED_SAMPLE_DATA = True


class TestConfig(Config):
    """Settings used by the automated tests (fast in-memory database)."""

    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    SOLVER_TIME_LIMIT = 10
    SEED_SAMPLE_DATA = False
