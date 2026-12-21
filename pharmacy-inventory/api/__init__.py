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
from api.routes.reconciliation_routes import (
    reconciliation_bp,
    get_discrepancies,
    get_discrepancy
)
from api.routes.order_routes import order_bp
from api.routes.administration_routes import administration_bp
from api.routes.barcode_routes import barcode_bp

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
    app.register_blueprint(order_bp)
    app.register_blueprint(administration_bp)
    app.register_blueprint(barcode_bp)
    app.add_url_rule(
    "/api/discrepancies",
    endpoint="get_all_discrepancies_short",
    view_func=get_discrepancies,
    methods=["GET"]
)

    app.add_url_rule(
        "/api/discrepancies/<case_id>",
        endpoint="get_discrepancy_short",
        view_func=get_discrepancy,
        methods=["GET"]
    )
    
    return app
