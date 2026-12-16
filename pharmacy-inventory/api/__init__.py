
from flask import Flask

from api.config import DevelopmentConfig, TestingConfig, ProductionConfig
from api.routes.product_routes import product_bp
from api.routes.batch_routes import batch_bp

def create_app(config_name="development"):

    app = Flask(__name__)

    configurations = {
        "development": DevelopmentConfig,
        "testing": TestingConfig,
        "production": ProductionConfig
    }

    app.config.from_object(
        configurations.get(config_name, DevelopmentConfig)
    )

    @app.route("/api/health", methods=["GET"])
    def health_check():
        return {
            "status": "success",
            "message": "Pharmacy Inventory API is running"
        }, 200

    app.register_blueprint(product_bp)
    app.register_blueprint(batch_bp)

    return app
