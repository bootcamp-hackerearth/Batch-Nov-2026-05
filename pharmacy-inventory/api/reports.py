
from datetime import date, datetime, time, timedelta

from flask import Blueprint, request, jsonify
from extensions import db
from models import ControlledHandover, DiscrepancyCase

reports_bp = Blueprint("reports", __name__)


@reports_bp.route("/reports/reconciliation", methods=["GET"])
def reconciliation_api():
    report_date = request.args.get("date")

    if not report_date:
        return jsonify({"error": "Report date is required (YYYY-MM-DD)"}), 400

    try:
        if not isinstance(report_date, str):
            raise ValueError

        selected_date = date.fromisoformat(report_date)

    except (ValueError, TypeError):
        return jsonify({"error": "Invalid date. Use YYYY-MM-DD"}), 400

    start = datetime.combine(selected_date, time.min)
    end = start + timedelta(days=1)

    try:
        handovers = ControlledHandover.query.filter(
            ControlledHandover.at >= start,
            ControlledHandover.at < end
        ).order_by(ControlledHandover.at.asc()).all()

        cases = DiscrepancyCase.query.filter(
            DiscrepancyCase.opened_at >= start,
            DiscrepancyCase.opened_at < end
        ).order_by(DiscrepancyCase.opened_at.asc()).all()

        report = []

        for handover in handovers:
            report.append({
                "product_id": handover.product_id,
                "location": handover.location,
                "ledger": str(handover.expected),
                "counted": str(handover.counted),
                "variance": str(handover.variance),
                "staff_1": handover.staff_1,
                "staff_2": handover.staff_2,
                "at": handover.at.isoformat() if handover.at else None
            })

        discrepancies = []

        for case in cases:
            variance = case.counted - case.expected

            discrepancies.append({
                "case_id": case.case_id,
                "product_id": case.product_id,
                "location": case.location,
                "expected": str(case.expected),
                "counted": str(case.counted),
                "variance": str(variance),
                "status": case.status
            })

        return jsonify({
            "date": selected_date.isoformat(),
            "total_records": len(report),
            "total_discrepancies": len(discrepancies),
            "report": report,
            "discrepancies": discrepancies
        }), 200

    except Exception:
        db.session.rollback()
        return jsonify({"error": "Reconciliation report could not be generated"}), 500
