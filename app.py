"""
Start here.

    flask --app app init-db       # create the tables (and the append-only triggers)
    flask --app app reset-db      # empty everything and start again
    flask --app app seed          # load sample_data.json
    flask --app app run           # start the API on http://127.0.0.1:5000
    flask --app app run-expiry    # F-05 job (schedule it daily at 00:15)
"""

from flask import Flask, jsonify
from sqlalchemy.exc import DBAPIError

from config import Config
from database import db, init_db
from errors import AppError
from routes import api


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    db.init_app(app)
    app.register_blueprint(api)

    with app.app_context():
        init_db()

    register_error_handlers(app)
    register_commands(app)

    @app.get("/")
    def home():
        return jsonify({"app": "Medication dispensing & inventory (HC-CP-05)",
                        "api": "/api/v1"})

    return app











































def register_error_handlers(app):

    @app.errorhandler(AppError)
    def handle_app_error(error):
        db.session.rollback()
        return jsonify(error.to_dict()), error.status_code

    @app.errorhandler(DBAPIError)
    def handle_db_error(error):
        # e.g. the append-only trigger refused an UPDATE (T-07)
        db.session.rollback()
        return jsonify({"error": str(error.orig)}), 409

    @app.errorhandler(404)
    def not_found(error):
        return jsonify({"error": "not found"}), 404


def register_commands(app):

    @app.cli.command("init-db")
    def init_db_command():
        init_db()
        print("Database ready.")

    @app.cli.command("seed")
    def seed_command():
        from seed import Seeder
        from models import Product
        if Product.query.first():
            print("Database already has data. Run `flask --app app reset-db` to start fresh.")
            return
        Seeder().run()
        print("Sample data loaded.")

    @app.cli.command("reset-db")
    def reset_db_command():
        """Delete every table and create them again (all data is lost)."""
        db.drop_all()
        init_db()
        print("Database emptied. Run `flask --app app seed` to load sample data.")

    @app.cli.command("run-expiry")
    def run_expiry_command():
        from services import ExpiryService
        print(ExpiryService().run())


# `flask --app app ...` finds create_app() by itself.
# `python app.py` also works:
if __name__ == "__main__":
    create_app().run(debug=True)
