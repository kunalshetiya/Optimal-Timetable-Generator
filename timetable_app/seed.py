"""Sample data so the app can be demoed right after it starts."""

from .models import (db, User, Program, Batch, Professor, ProfessorUnavailability,
                     Room, Course)

PROGRAMS = [
    # id, name, students
    (1, "BTech CSBS", 60),
    (2, "BTech CSE", 60),
    (3, "BTech CSF", 60),
    (4, "BTech AIDS", 60),
]

PROFESSORS = [
    # id, name, email, max hours per week
    (1, "Dr. Rajesh Kumar", "rajesh.kumar@university.edu", 20),
    (2, "Dr. Anjali Sharma", "anjali.sharma@university.edu", 20),
    (3, "Dr. Amit Verma", "amit.verma@university.edu", 20),
    (4, "Dr. Pooja Mehta", "pooja.mehta@university.edu", 20),
    (5, "Dr. Suresh Rao", "suresh.rao@university.edu", 20),
    (6, "Dr. Neha Gupta", "neha.gupta@university.edu", 20),
    (7, "Dr. Ramesh Iyer", "ramesh.iyer@university.edu", 20),
    (8, "Dr. Priya Deshmukh", "priya.deshmukh@university.edu", 20),
    (9, "Dr. Vishal Patil", "vishal.patil@university.edu", 20),
    (10, "Dr. Kavita Joshi", "kavita.joshi@university.edu", 20),
]

# Faculty availability: (professor id, day, slot) when they cannot teach
UNAVAILABLE = [
    (1, "Saturday", slot) for slot in range(1, 9)
] + [
    (2, "Monday", 1), (2, "Monday", 2),
    (5, "Friday", 7), (5, "Friday", 8),
]

ROOMS = [
    # room no, name, capacity, type
    ("L201", "Computer Lab 1", 30, "lab"),
    ("L202", "Computer Lab 2", 30, "lab"),
    ("L203", "Computer Lab 3", 30, "lab"),
    ("L204", "Computer Lab 4", 30, "lab"),
    ("R101", "Classroom 1", 60, "lecture"),
    ("R102", "Classroom 2", 60, "lecture"),
    ("R103", "Classroom 3", 60, "lecture"),
    ("R104", "Classroom 4", 60, "lecture"),
]

COURSES = [
    # code, name, program id, professor id, weekly hours, is lab, batch division, elective group
    ("CSBS101", "Business Analytics", 1, 8, 3, False, False, None),
    ("CSBS102", "Financial Computing", 1, 8, 3, False, False, None),
    ("CSBS103", "Marketing & IT", 1, 5, 3, False, False, None),
    ("CSBS104", "Database Management Systems", 1, 6, 3, False, False, None),
    ("CSBS105", "Automata Theory", 1, 2, 3, False, False, None),
    ("CSBS106", "Computer Networks", 1, 7, 3, False, False, None),
    ("CSBSL101", "Database Management Systems Lab", 1, 8, 2, True, True, None),

    ("CS101", "Data Structures", 2, 4, 3, False, False, None),
    ("CS102", "Algorithms", 2, 3, 3, False, False, None),
    ("CS103", "Database Systems", 2, 1, 3, False, False, None),
    ("CS104", "Operating Systems", 2, 1, 4, False, False, None),
    ("CS105", "Computer Networks", 2, 4, 3, False, False, None),
    ("CS106", "Machine Learning", 2, 3, 3, False, False, None),
    ("CS107", "Artificial Intelligence", 2, 3, 3, False, False, None),
    ("CS108", "Cyber Security", 2, 9, 3, False, False, "CSE-E1"),
    ("CS109", "Software Engineering", 2, 2, 3, False, False, None),
    ("CS110", "Cloud Computing", 2, 4, 3, False, False, "CSE-E1"),
    ("CSL101", "Database Systems Lab", 2, 10, 2, True, True, None),
    ("CSL102", "Operating Systems Lab", 2, 9, 2, True, True, None),

    ("CSF101", "Cryptography", 3, 6, 3, False, False, None),
    ("CSF102", "Blockchain Technology", 3, 6, 3, False, False, None),
    ("CSFL101", "Blockchain Security Lab", 3, 9, 2, True, True, None),

    ("AIDS101", "Deep Learning", 4, 5, 3, False, False, None),
    ("AIDS102", "Natural Language Processing", 4, 5, 3, False, False, None),
    ("AIDS103", "Big Data Analytics", 4, 7, 3, False, False, "AIDS-E1"),
    ("AIDS104", "Reinforcement Learning", 4, 10, 3, False, False, "AIDS-E1"),
    ("AIDS105", "AI Ethics & Bias", 4, 1, 3, False, False, None),
    ("AIDSL101", "Machine Learning Lab", 4, 2, 2, True, True, None),
]


def seed_sample_data():
    """Insert the sample data, but only into an empty database."""
    if Program.query.first() is not None:
        return

    admin = User(username="admin", email="admin@university.edu", role="admin")
    admin.set_password("admin123")
    db.session.add(admin)

    for program_id, name, capacity in PROGRAMS:
        program = Program(id=program_id, name=name, capacity=capacity)
        program.batches = [Batch(name="A1"), Batch(name="A2")]
        db.session.add(program)

    for professor_id, name, email, max_hours in PROFESSORS:
        db.session.add(Professor(id=professor_id, name=name, email=email, max_hours=max_hours))

    for professor_id, day, slot in UNAVAILABLE:
        db.session.add(ProfessorUnavailability(professor_id=professor_id, day=day, slot=slot))

    for room_no, name, capacity, room_type in ROOMS:
        db.session.add(Room(room_no=room_no, name=name, capacity=capacity, room_type=room_type))

    for code, name, program_id, professor_id, hours, is_lab, batch_division, group in COURSES:
        db.session.add(Course(code=code, name=name, program_id=program_id,
                              professor_id=professor_id, weekly_hours=hours, is_lab=is_lab,
                              batch_division=batch_division, elective_group=group))

    db.session.commit()
