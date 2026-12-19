
from datetime import datetime, time, timedelta

from models import ControlledHandover, DiscrepancyCase


class ReconciliationManager:

    def generate_report(self, report_date):
        start = datetime.combine(report_date, time.min)
        end = start + timedelta(days=1)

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
            discrepancies.append({
                "case_id": case.case_id,
                "product_id": case.product_id,
                "location": case.location,
                "expected": str(case.expected),
                "counted": str(case.counted),
                "variance": str(case.counted - case.expected),
                "status": case.status
            })

        return {
            "date": report_date.isoformat(),
            "total_records": len(report),
            "total_discrepancies": len(discrepancies),
            "report": report,
            "discrepancies": discrepancies
        }
