
from flask import Flask
from api.config import DevelopmentConfig, TestingConfig, ProductionConfig
from api.routes.product_routes import product_bp
from api.routes.batch_routes import batch_bp
from api.routes.movement_routes import movement_bp
from api.routes.dispense_routes import dispense_bp
from api.routes.bedside_routes import bedside_bp
from api.routes.expiry_routes import expiry_bp
from api.routes.ledger_routes import ledger_bp
from api.routes.handover_routes import handover_bp
from api.routes.reconciliation_routes import reconciliation_bp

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
    app.register_blueprint(movement_bp)
    app.register_blueprint(dispense_bp)
    app.register_blueprint(bedside_bp)
    app.register_blueprint(expiry_bp)
    app.register_blueprint(ledger_bp)
    app.register_blueprint(handover_bp)
    app.register_blueprint(reconciliation_bp)
    
    return app
