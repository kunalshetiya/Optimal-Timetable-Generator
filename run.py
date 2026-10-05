import os

from timetable_app import create_app

app = create_app()

if __name__ == "__main__":
    # Docker sets HOST=0.0.0.0 so the app is reachable from outside the container
    app.run(host=os.getenv("HOST", "127.0.0.1"), port=5000,
            debug=os.getenv("FLASK_DEBUG", "1") == "1")
