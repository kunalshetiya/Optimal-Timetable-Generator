# Optimal Timetable Generator

A constraint-based academic timetable generator built with **Python, Flask and Google OR-Tools (CP-SAT)**,
backed by **PostgreSQL** and packaged with **Docker**.

Pick programs and courses on the dashboard, click *Generate*, and the solver builds a clash-free weekly
timetable that you can view program-wise, professor-wise or room-wise (and download as PDF).

## Scheduling constraints

| Constraint | How it is handled |
|---|---|
| Faculty availability | Professors are never scheduled in their unavailable slots |
| Faculty workload | A professor never exceeds their max weekly hours |
| Classroom capacity | A class only goes to a room big enough for its students (or one batch, for batch labs) |
| Subject / resource conflicts | No program, batch, professor or room is double-booked |
| Laboratory requirements | Labs use lab rooms, run as 2 back-to-back hours, never across a break, and can be split by batch |
| Elective combinations | Electives in the same group run in parallel, so students can choose one |
| Spread | A course is taught at most once per day |
| Multiple runs | Generating one program keeps the slots already used by other programs free |

## Project structure

```
timetable_app/
  __init__.py     app factory (create_app)
  config.py       settings (PostgreSQL via DATABASE_URL, SQLite fallback)
  models.py       SQLAlchemy database models
  scheduler.py    OR-Tools constraint model (pure Python, no database code)
  services.py     loads data for the scheduler, saves and formats timetables
  routes.py       JSON API endpoints
  validation.py   reusable input validation
  errors.py       centralized error handling (every error is returned as JSON)
  seed.py         sample programs, courses, professors, rooms and an admin user
frontend/         HTML/CSS pages (served by Flask)
tests/            pytest test suite
```

## Run with Docker (Flask + PostgreSQL)

```bash
docker compose up --build
```

Open http://localhost:5000 and log in with **admin / admin123**.

## Run locally (no database server needed)

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows  (Linux/Mac: source .venv/bin/activate)
pip install -r requirements.txt
python run.py
```

Without `DATABASE_URL` the app uses a local SQLite file, so it starts with no setup.
To use your own PostgreSQL instead, copy `.env.example` to `.env` and set `DATABASE_URL`.

## Tests

```bash
pytest                                    # locally
docker compose run --rm web pytest        # inside Docker
```

The suite has 168 tests covering the API, scheduling constraints, input validation, resource conflicts,
error handling and database logic. It prints a coverage report and writes a JUnit-style XML report to
`reports/junit.xml` (for CI tools).

## API

| Method | Endpoint | Description |
|---|---|---|
| POST | `/login`, `/logout` | Session login / logout |
| GET | `/get_programs`, `/get_professors`, `/get_rooms` | Lookup data |
| POST | `/get_courses` | Courses of the selected programs |
| POST | `/generate_timetable` | Run the solver and save the timetable (login required) |
| GET | `/view_timetable/<program_id>` | Week grid for a program |
| GET | `/view_professor_timetable/<name>` | Timetable of one professor |
| GET | `/view_room_timetable/<room_no>` | Timetable of one room |
| GET | `/health` | Health check (also checks the database) |

## Team

Vaibhav Chutani, Kunal Shetiya, Shruti Jain, Sruja Pisal
