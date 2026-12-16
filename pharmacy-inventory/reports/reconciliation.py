
class ReconciliationService:

    def reconciliation_report(self, ledger_data, physical_counts):
        report = []
        discrepancies = []

        for ledger_item in ledger_data:
            for count_item in physical_counts:

                if (
                    ledger_item["product_id"] == count_item["product_id"]
                    and ledger_item["location"] == count_item["location"]
                ):
                    ledger = ledger_item["ledger"]
                    counted = count_item["counted"]

                    variance = counted - ledger

                    report_item = {
                        "product_id": ledger_item["product_id"],
                        "location": ledger_item["location"],
                        "ledger": ledger,
                        "counted": counted,
                        "variance": variance
                    }

                    report.append(report_item)

                    if ledger_item["is_controlled"] and variance != 0:
                        discrepancy = {
                            "case_id": "D" + str(
                                len(discrepancies) + 1
                            ).zfill(3),
                            "product_id": ledger_item["product_id"],
                            "location": ledger_item["location"],
                            "ledger": ledger,
                            "counted": counted,
                            "variance": variance,
                            "status": "open"
                        }

                        discrepancies.append(discrepancy)

        return report, discrepancies


# Backward compatibility wrapper

def reconciliation_report(ledger_data, physical_counts):
    service = ReconciliationService()

    return service.reconciliation_report(
        ledger_data,
        physical_counts
    )
