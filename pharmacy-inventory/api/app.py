"""Section 14 Flask REST API for Pharmacy Inventory (HC-CP-05)."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from flask import Flask, jsonify, request
from db import DatabaseManager
from services import (
    BedsideService,
    ControlledService,
    DispenseService,
    InventoryService,
    ReconciliationService,
)


def create_app(database_url=None):
    """Create and configure the Flask application."""
    app = Flask(__name__)
    db = DatabaseManager(database_url=database_url)
    db.init_db()
    app.config["DB_MANAGER"] = db

    @app.post("/api/v1/receipts")
    def receive_stock():
        payload = request.get_json(force=True) or {}
        with db.get_session() as session:
            status, body = InventoryService(session).receive_stock(
                product_id=payload["product_id"],
                lot_number=payload["lot_number"],
                expiry_date=payload["expiry_date"],
                quantity=payload["quantity"],
                location=payload["location"],
                actor_id=payload.get("actor_id", "api"),
            )
            return jsonify(body), status

    @app.post("/api/v1/dispense")
    def dispense():
        payload = request.get_json(force=True) or {}
        with db.get_session() as session:
            status, body = DispenseService(session).dispense(
                order_id=payload["order_id"],
                quantity=payload["quantity"],
                actor_id=payload.get("actor_id", "api"),
            )
            return jsonify(body), status

    @app.post("/api/v1/administrations/verify")
    def verify_administration():
        payload = request.get_json(force=True) or {}
        with db.get_session() as session:
            status, body = BedsideService(session).verify_and_administer(
                order_id=payload["order_id"],
                patient_wristband_id=payload["patient_wristband_id"],
                scanned_barcode=payload["scanned_barcode"],
                dose=payload.get("dose"),
                route=payload.get("route"),
                batch_id=payload.get("batch_id"),
            )
            return jsonify(body), status

    @app.post("/api/v1/controlled/handover")
    def controlled_handover():
        payload = request.get_json(force=True) or {}
        with db.get_session() as session:
            status, body = ControlledService(session).shift_handover(
                location=payload["location"],
                counts=payload.get("counts", []),
                staff_1=payload.get("staff_1"),
                staff_2=payload.get("staff_2"),
            )
            return jsonify(body), status

    @app.get("/api/v1/reports/reconciliation")
    def reconciliation_report():
        target_date = request.args.get("date")
        with db.get_session() as session:
            status, body = ReconciliationService(session).daily_reconciliation(
                target_date=target_date
            )
            return jsonify(body), status

    @app.post("/api/v1/batches/<batch_id>/quarantine")
    def quarantine_batch(batch_id):
        payload = request.get_json(force=True) or {}
        with db.get_session() as session:
            status, body = InventoryService(session).quarantine_batch(
                batch_id=batch_id,
                reason=payload.get("reason", ""),
            )
            return jsonify(body), status

    return app


if __name__ == "__main__":
    create_app().run(debug=True)
