# Medication Dispensing & Inventory (`HC-CP-05`)

## Overview
This project implements the **Medication dispensing & inventory** workflow under **Pharmacy & Supply Chain (SD-04)** for **HC-CP-05**. Patient safety is the overriding requirement: stock is tracked by batch and expiry, dispensing follows first-expiry first-out (FEFO) against active orders, bedside administration verifies five match points with no override allowed, stock movements are append-only, and controlled substances are tracked through a ledger, shift handovers, and reconciliation.

## Features (`F-01` to `F-07`)
* **F-01 Product master:** Stores each product with `product_id`, `name`, `form` (`tablet`, `injection`, `syrup`, `other`), `strength`, `controlled_schedule` (nullable), `standard_unit`, and barcode mappings (`barcode`, `product_id`, `symbology` such as `GTIN-14`, `GS1-128`, `local`).
* **F-02 Batch and stock:** Tracks stock by batch (`batch_id`, `product_id`, `lot_number`, `expiry_date`, `quantity_on_hand`, `location`, `status`: `available`, `quarantined`, `near_expiry`, `empty`) created on receipt, alongside append-only stock movements (`movement_id`, `batch_id`, `type`: `receive`, `issue`, `dispense`, `administer`, `return`, `waste`, `adjust`, signed `quantity`, `order_id`, `actor_id`, `at`).
* **F-03 Dispense:** Dispenses against an active `medication_order` using first-expiry first-out (FEFO) among non-quarantined, non-expired batches, reduces `quantity_on_hand`, writes a `dispense` movement, and records a `controlled_ledger` entry (`entry_id`, `product_id`, `location`, `movement_id`, `running_balance`) when dispensing a controlled product.
* **F-04 Bedside verification:** At administration, checks patient wristband against `order.patient_id`, scanned product barcode against `order.product_id`, dose within tolerance `0`, route, and administration window (`scheduled_time +/- 60 minutes` for scheduled doses). Any mismatch blocks administration with no override and logs the result/reason (`administered` or `blocked`).
* **F-05 Expiry job:** Scheduled daily at `00:15` local time (`Asia/Kolkata`) to quarantine batches with `expiry_date` on or before today and flag batches within `30` days (`NEAR_EXPIRY_DAYS = 30`) as `near_expiry`.
* **F-06 Controlled substance ledger:** Maintains `running_balance` per controlled product and location across movements, and records shift handovers requiring two different staff members (`staff_1` and `staff_2`); any difference between counted and ledger balance opens a `discrepancy_case`.
* **F-07 Reconciliation:** Compares ledger balance with physical count by product and location, reporting variances and always reporting any variance above `0` for controlled products or opening a discrepancy case when a controlled count does not reconcile.

## Key Business Rules (`R-01` to `R-07`) & Configuration
* **R-01:** Bedside verification must match patient, product, dose, route, and time window (`+/- 60` minutes); no override is allowed.
* **R-02:** FEFO issues from the batch with the earliest expiry among available batches for the product.
* **R-03:** Quarantined and expired batches are never dispensed or administered.
* **R-04:** Controlled substance handover requires two different staff members.
* **R-05 / F-07:** Variances are tracked by product and location; controlled substance discrepancies open a `discrepancy_case`.
* **R-06:** Every movement is append-only; corrections are recorded via a new `adjust` movement rather than editing existing rows.
* **R-07:** Near-expiry batches (within `30` days) display a warning and remain dispensable under FEFO until expired or quarantined.
* **Default settings:** `ADMIN_WINDOW_MINUTES=60`, `NEAR_EXPIRY_DAYS=30`, `EXPIRY_JOB_TIME=00:15`, `TIMEZONE=Asia/Kolkata`.

## Repository Structure
```text
pharmacy-inventory/
  catalogue/         # product and barcode master (F-01)
  stock/             # batches, receipts, movements (F-02, R-06)
  dispense/          # fefo.py (F-03, R-02)
  bedside/           # verify.py (F-04, R-01)
  expiry/            # job.py (F-05, R-03, R-07)
  controlled/        # ledger.py, handover.py (F-06, R-04)
  reports/           # reconciliation.py (F-07, R-05)
  api/
  tests/             # T-01 to T-08
  scripts/           # seed.py