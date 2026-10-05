import logging
import os

from dotenv import load_dotenv
from flask import Flask

from .config import Config
from .errors import register_error_handlers
from .models import db
from .routes import api
from .seed import seed_sample_data

load_dotenv()
logging.basicConfig(level=logging.INFO)

# The HTML/CSS pages live in the "frontend" folder and are served at "/"
FRONTEND_FOLDER = os.path.join(os.path.dirname(os.path.dirname(__file__)), "frontend")


def create_app(config_class=Config):
    """Application factory: builds and configures the Flask app."""
    app = Flask(__name__, static_folder=FRONTEND_FOLDER, static_url_path="")
    app.config.from_object(config_class)

    db.init_app(app)
    register_error_handlers(app)
    app.register_blueprint(api)

    with app.app_context():
        db.create_all()
        if app.config["SEED_SAMPLE_DATA"]:
            seed_sample_data()

    return app
