from werkzeug.exceptions import HTTPException
from flask import Flask, jsonify
from flask_cors import CORS
from config import DevelopmentConfig
from extensions import db, migrate


def create_app(config_class=DevelopmentConfig):
    app = Flask(__name__)
    app.config.from_object(config_class)

    db.init_app(app)
    import models
    migrate.init_app(app, db)

    CORS(app)

    from api.receipts import receipts_bp
    from api.dispense import dispense_bp
    from api.administrations import administrations_bp
    from api.controlled import controlled_bp
    from api.reports import reports_bp
    from api.batches import batches_bp
    from api.products import products_bp

    app.register_blueprint(receipts_bp, url_prefix="/api/v1")
    app.register_blueprint(dispense_bp, url_prefix="/api/v1")
    app.register_blueprint(administrations_bp, url_prefix="/api/v1")
    app.register_blueprint(controlled_bp, url_prefix="/api/v1")
    app.register_blueprint(reports_bp, url_prefix="/api/v1")
    app.register_blueprint(batches_bp, url_prefix="/api/v1")
    app.register_blueprint(products_bp, url_prefix="/api/v1")

    @app.route("/")
    def home():
        return jsonify({"message": "Pharmacy Inventory API is running"})

    @app.errorhandler(404)
    def not_found(error):
        return jsonify({"error": "Resource not found"}), 404

    @app.errorhandler(500)
    def internal_error(error):
        db.session.rollback()
        return jsonify({"error": "Internal server error"}), 500

    @app.errorhandler(Exception)
    def handle_exception(error):
        db.session.rollback()

        if isinstance(error, HTTPException):
            return jsonify({"error": error.description}), error.code

        return jsonify({"error": "An unexpected error occurred"}), 500

    from expiry.commands import register_expiry_commands
    register_expiry_commands(app)

    return app
