"""
REST API. Paths follow the API table in the TDD (page 116).

Each route does three things only:
  1. read the JSON body / query string
  2. call one service method
  3. return JSON with the right status code
"""

from flask import Blueprint, jsonify, request

from errors import Invalid
from models import DiscrepancyCase, LedgerEntry
from services import (BedsideService, DispenseService, ExpiryService, LedgerService,
                      OrderService, ProductService, ReconciliationService, StockService)

api = Blueprint("api", __name__, url_prefix="/api/v1")

products = ProductService()
ledger = LedgerService()
stock = StockService(ledger)
dispensing = DispenseService(stock)
bedside = BedsideService(products)
expiry = ExpiryService()
reconciliation = ReconciliationService(ledger)
orders = OrderService()


def body(*required):
    """Read the JSON body and make sure the required fields are there."""
    data = request.get_json(silent=True) or {}
    missing = [f for f in required if data.get(f) in (None, "")]
    if missing:
        raise Invalid("missing fields: " + ", ".join(missing))
    return data


def as_list(rows):
    return [r.to_dict() for r in rows]


# ---------- F-01 Products ----------

@api.post("/products")
def create_product():
    d = body("product_id", "name", "form", "strength", "standard_unit")
    product = products.create(d["product_id"], d["name"], d["form"], d["strength"],
                              d["standard_unit"], d.get("controlled_schedule"),
                              d.get("barcodes"), d.get("reorder_level", 0))
    return jsonify(product.to_dict()), 201


@api.get("/products")
def list_products():
    controlled_only = request.args.get("controlled") == "true"
    return jsonify(as_list(products.list(controlled_only)))


@api.get("/products/<product_id>")
def get_product(product_id):
    return jsonify(products.get(product_id).to_dict())


@api.patch("/products/<product_id>")
def update_product(product_id):
    return jsonify(products.update(product_id, **body()).to_dict())


@api.post("/products/<product_id>/barcodes")
def add_barcode(product_id):
    d = body("barcode")
    mapping = products.add_barcode(product_id, d["barcode"], d.get("symbology", "local"))
    return jsonify(mapping.to_dict()), 201


# ---------- F-02 Stock ----------

@api.post("/receipts")
def receive_stock():
    d = body("product_id", "lot_number", "expiry_date", "quantity", "location")
    batch = stock.receive(d["product_id"], d["lot_number"], d["expiry_date"],
                          d["quantity"], d["location"], d.get("actor_id", "system"))
    return jsonify({"batch_id": batch.batch_id}), 201


@api.get("/batches")
def list_batches():
    return jsonify(as_list(stock.list_batches(request.args.get("product_id"))))


@api.post("/batches/<batch_id>/quarantine")
def quarantine_batch(batch_id):
    d = body()
    batch = stock.quarantine(batch_id, d.get("reason", "manual quarantine"))
    return jsonify({"status": batch.status})


@api.post("/batches/<batch_id>/movements")
def add_movement(batch_id):
    """issue, return, waste or adjust one batch."""
    d = body("type", "quantity", "actor_id")
    actions = {"issue": stock.issue, "return": stock.return_stock,
               "waste": stock.waste, "adjust": stock.adjust}
    action = actions.get(d["type"])
    if action is None:
        raise Invalid("type must be issue, return, waste or adjust")
    args = [batch_id, d["quantity"], d["actor_id"]]
    if d.get("reason"):
        args.append(d["reason"])
    return jsonify(action(*args).to_dict()), 201


@api.get("/movements")
def list_movements():
    return jsonify(as_list(stock.list_movements(request.args.get("batch_id"))))


@api.get("/reports/reorder")
def reorder_report():
    return jsonify(stock.reorder_alerts())


# ---------- Orders ----------

@api.post("/orders")
def create_order():
    d = body("order_id", "patient_id", "product_id", "dose", "unit", "route", "scheduled_time")
    order = orders.create(d["order_id"], d["patient_id"], d["product_id"], d["dose"],
                          d["unit"], d["route"], d["scheduled_time"])
    return jsonify(order.to_dict()), 201


@api.get("/orders")
def list_orders():
    return jsonify(as_list(orders.list(request.args.get("patient_id"))))


@api.post("/orders/<order_id>/cancel")
def cancel_order(order_id):
    return jsonify(orders.cancel(order_id).to_dict())


# ---------- F-03 Dispense ----------

@api.post("/dispense")
def dispense():
    d = body("order_id", "quantity")
    movements = dispensing.dispense(d["order_id"], d["quantity"], d.get("actor_id", "pharmacy"))
    return jsonify({"batch_id": movements[0].batch_id,
                    "movement_id": movements[0].movement_id,
                    "movements": as_list(movements)}), 201


# ---------- F-04 Bedside ----------

@api.get("/patients/<patient_id>/active-orders")
def active_orders(patient_id):
    return jsonify(as_list(bedside.active_orders(patient_id)))


@api.post("/administrations/verify")
def verify_administration():
    d = body("order_id", "patient_wristband_id", "scanned_barcode", "dose", "route")
    record = bedside.verify(d["order_id"], d["patient_wristband_id"], d["scanned_barcode"],
                            d["dose"], d["route"], d.get("nurse_id"), d.get("at"))
    if record.result == "blocked":
        return jsonify({"result": "blocked", "block_reason": record.block_reason,
                        "admin_id": record.admin_id}), 409
    return jsonify({"result": "administered", "admin_id": record.admin_id}), 200


# ---------- F-05 Expiry ----------

@api.post("/expiry/run")
def run_expiry():
    d = body()
    return jsonify(expiry.run(d.get("date")))


@api.get("/expiry/warnings")
def expiry_warnings():
    return jsonify(as_list(expiry.near_expiry_warnings()))


# ---------- F-06 Controlled ledger ----------

@api.post("/controlled/handover")
def handover():
    d = body("location", "counts")
    cases = ledger.handover(d["location"], d["counts"], d.get("staff_1"), d.get("staff_2"))
    return jsonify({"discrepancies": as_list(cases)})


@api.get("/controlled/ledger")
def ledger_rows():
    query = LedgerEntry.query
    if request.args.get("product_id"):
        query = query.filter_by(product_id=request.args["product_id"])
    if request.args.get("location"):
        query = query.filter_by(location=request.args["location"])
    return jsonify(as_list(query.order_by(LedgerEntry.at).all()))


@api.get("/discrepancies")
def list_discrepancies():
    return jsonify(as_list(DiscrepancyCase.query.order_by(DiscrepancyCase.opened_at).all()))


# ---------- F-07 Reconciliation ----------

@api.post("/counts")
def cycle_count():
    d = body("location", "counts", "counted_by")
    return jsonify(reconciliation.cycle_count(d["location"], d["counts"], d["counted_by"])), 201


@api.get("/reports/reconciliation")
def reconciliation_report():
    return jsonify(reconciliation.report(request.args.get("date")))
