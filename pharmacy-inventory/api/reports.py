
from datetime import date

from flask import Blueprint, request, jsonify
from extensions import db
from reports.reconciliation import ReconciliationManager

reports_bp = Blueprint("reports", __name__)

reconciliation_manager = ReconciliationManager()


@reports_bp.route("/reports/reconciliation", methods=["GET"])
def reconciliation_api():
    report_date = request.args.get("date")

    if not report_date:
        return jsonify({
            "error": "Report date is required (YYYY-MM-DD)"
        }), 400

    try:
        selected_date = date.fromisoformat(report_date)
    except (ValueError, TypeError):
        return jsonify({
            "error": "Invalid date. Use YYYY-MM-DD"
        }), 400

    try:
        result = reconciliation_manager.generate_report(selected_date)
        return jsonify(result), 200

    except Exception:
        db.session.rollback()
        return jsonify({
            "error": "Reconciliation report could not be generated"
        }), 500
