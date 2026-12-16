
import uuid
from controlled.ledger import ControlledDrugLedger


class ControlledDrugHandoverService:

    def __init__(self, ledger_service=None):
        self.ledger_service = ledger_service or ControlledDrugLedger()

    @staticmethod
    def _error(message):
        return {"status_code": 422, "error": message}

    def shift_handover(
        self, data, location, counts, staff_1, staff_2, at=None
    ):

        at = at or self.ledger_service.now_local().isoformat()

        s1 = (staff_1 or "").strip()
        s2 = (staff_2 or "").strip()

        if not s1 or not s2:
            return self._error("two staff members are required")

        if s1 == s2:
            return self._error("same person for both staff")

        if not counts:
            return self._error("no counts given")

        # Validate all counts before saving anything
        for count in counts:
            product_id = count.get("product_id")
            product = self.ledger_service.find_product(data, product_id)

            if not self.ledger_service.is_controlled(product):
                return self._error(
                    f"{product_id} is not a controlled product"
                )

            if count.get("counted") is None or count["counted"] < 0:
                return self._error(
                    f"invalid count for {product_id}"
                )

        # Compare physical counts with ledger balances
        discrepancies = []

        for count in counts:
            product_id = count["product_id"]

            expected = self.ledger_service.get_ledger_balance(
                data, product_id, location
            )

            variance = count["counted"] - expected

            if variance != 0:
                case = {
                    "case_id": str(uuid.uuid4()),
                    "product_id": product_id,
                    "location": location,
                    "expected": expected,
                    "counted": count["counted"],
                    "variance": variance,
                    "status": "open",
                    "opened_at": at,
                    "staff_1": s1,
                    "staff_2": s2,
                }

                data.setdefault("discrepancies", []).append(case)
                discrepancies.append(case)

        data.setdefault("handovers", []).append({
            "handover_id": str(uuid.uuid4()),
            "location": location,
            "counts": counts,
            "staff_1": s1,
            "staff_2": s2,
            "at": at,
            "discrepancy_count": len(discrepancies),
        })

        return {
            "status_code": 200,
            "discrepancies": discrepancies
        }


# Backward compatibility wrapper

def _error(message):
    return ControlledDrugHandoverService._error(message)


def shift_handover(data, location, counts, staff_1, staff_2, at=None):
    service = ControlledDrugHandoverService()

    return service.shift_handover(
        data, location, counts, staff_1, staff_2, at
    )
