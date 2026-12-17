# Medication Dispensing & Inventory (HC-CP-05): OOP + Flask + MySQL

This is the same capstone, rebuilt in three ways:

1. **OOP.** Every feature is a class, and every table is a class.
2. **Flask.** The CLI menu is replaced by a REST API (the paths follow the TDD).
3. **MySQL.** It uses MySQL through Flask-SQLAlchemy and PyMySQL instead of a JSON file.

## 1. Set up MySQL (one time)

Open the MySQL shell (`mysql -u root -p`) or MySQL Workbench and run:

```sql
CREATE DATABASE pharmacy      CHARACTER SET utf8mb4 COLLATE utf8mb4_bin;
CREATE DATABASE pharmacy_test CHARACTER SET utf8mb4 COLLATE utf8mb4_bin;

CREATE USER 'pharmacy'@'localhost' IDENTIFIED BY 'pharmacy123';
GRANT ALL ON pharmacy.*      TO 'pharmacy'@'localhost';
GRANT ALL ON pharmacy_test.* TO 'pharmacy'@'localhost';
FLUSH PRIVILEGES;
```

- `utf8mb4_bin` makes text comparisons **case-sensitive**, so the barcode `hosp-001` never matches `HOSP-001`. That matters for patient safety.
- `pharmacy_test` is only for `pytest`, so the tests never touch your real data.
- To use your own user and password instead, edit `DEFAULT_DB` and `DEFAULT_TEST_DB` in `config.py`, or set environment variables:
  `DATABASE_URL=mysql+pymysql://USER:PASSWORD@localhost:3306/pharmacy`

## 2. Run it

```bash
pip install -r requirements.txt

flask --app app init-db      # creates all tables + the append-only triggers
flask --app app seed         # loads sample_data.json
flask --app app run          # API at http://127.0.0.1:5000
```

Run the tests (they use the `pharmacy_test` database):
```bash
pytest
```

To start fresh: `flask --app app reset-db`, then `flask --app app seed`.

You can look at the data in MySQL Workbench, or in the shell:
```sql
USE pharmacy;
SHOW TABLES;
SELECT * FROM ledger_entry;
SHOW TRIGGERS;
```

**If `init-db` fails with error 1419 ("You do not have the SUPER privilege and binary logging is enabled")**, MySQL is blocking trigger creation for a normal user. Either run the app as `root`, or run this once as root:
`SET GLOBAL log_bin_trust_function_creators = 1;`

## Folder layout

```
pharmacy_app/
  app.py          create_app(), error handlers, flask commands
  config.py       settings (database URL, 60-min window, 30 days...)
  database.py     db object + MySQL append-only triggers (T-07)
  models.py       one class per table
  errors.py       AppError, NotFound, Conflict, Invalid
  clock.py        India-time helpers
  routes.py       the REST API
  seed.py         Seeder class: loads sample_data.json
  services/       one class per feature (all business rules live here)
    product_service.py         F-01  ProductService
    stock_service.py           F-02  StockService
    dispense_service.py        F-03  DispenseService
    bedside_service.py         F-04  BedsideService
    expiry_service.py          F-05  ExpiryService
    ledger_service.py          F-06  LedgerService
    reconciliation_service.py  F-07  ReconciliationService
    order_service.py                 OrderService
  tests/          35 tests incl. T-01 to T-08
```

## How the layers talk

```
HTTP request → routes.py → Service class → Model classes → MySQL
                   ↑                ↓
            JSON reply  ←  AppError (status code) or result
```

- **Models** only describe data, plus small helpers like `Product.is_controlled()` and `Batch.is_usable()`.
- **Services** hold the rules (FEFO, the 8 bedside checks, the two-person rule...).
- **Routes** only read the request, call a service and return JSON.

## OOP ideas used

| Idea | Where |
|---|---|
| Class and object | each service, each model (one object = one row) |
| Inheritance | every model inherits `to_dict()` from `BaseModel`; `NotFound`, `Conflict` and `Invalid` inherit from `AppError` |
| Encapsulation | private helpers start with `_` (e.g. `BedsideService._check`) |
| Composition | `StockService` has a `LedgerService`; `DispenseService` has a `StockService` |
| Method overriding | `Product.to_dict()` adds barcodes on top of `BaseModel.to_dict()` |

## API

| Method | Path | Feature |
|---|---|---|
| POST | /api/v1/products | F-01 create product |
| GET | /api/v1/products?controlled=true | F-01 list |
| GET / PATCH | /api/v1/products/{id} | F-01 read / update |
| POST | /api/v1/products/{id}/barcodes | F-01 add barcode |
| POST | /api/v1/receipts | F-02 receive stock (422 if expiry is in the past) |
| GET | /api/v1/batches | F-02 list batches |
| POST | /api/v1/batches/{id}/movements | F-02 issue / return / waste / adjust |
| POST | /api/v1/batches/{id}/quarantine | quarantine a batch |
| GET | /api/v1/movements | movement history |
| POST / GET | /api/v1/orders | medication orders |
| POST | /api/v1/dispense | F-03 FEFO dispense (409 order not active / no batch) |
| GET | /api/v1/patients/{id}/active-orders | F-04 list after wristband scan |
| POST | /api/v1/administrations/verify | F-04 verify (200 or 409 with block_reason) |
| POST | /api/v1/expiry/run | F-05 run expiry job |
| GET | /api/v1/expiry/warnings | F-05 near-expiry list |
| POST | /api/v1/controlled/handover | F-06 shift count (422 same staff) |
| GET | /api/v1/controlled/ledger | F-06 ledger rows |
| GET | /api/v1/discrepancies | open cases |
| POST | /api/v1/counts | F-07 cycle count (any product) |
| GET | /api/v1/reports/reconciliation?date= | F-07 daily report |
| GET | /api/v1/reports/reorder | FR-04 reorder alerts |

### Example: bedside verification

```bash
curl -X POST http://127.0.0.1:5000/api/v1/administrations/verify \
  -H "Content-Type: application/json" \
  -d '{"order_id":"ORD-001","patient_wristband_id":"PAT-002",
       "scanned_barcode":"8901001","dose":1,"route":"oral","nurse_id":"N1"}'
```
Reply: `409 {"result":"blocked","block_reason":"patient mismatch", ...}`

## What changed from the CLI version

- **The JSON file became MySQL.** Data is saved the moment each action finishes, not only on Exit.
- **T-07 is now a real MySQL trigger.** Any UPDATE or DELETE on `movement` or `ledger_entry` is refused by MySQL itself with error 1644, even from MySQL Workbench.
- **Dispense is all or nothing.** If anything fails, `rollback()` undoes every change.
- **Fixed gaps from the old version:**
  - normal drugs can now be counted (`/counts`) and appear in reconciliation
  - `adjust`, `return` and `waste` movements were added (R-06)
  - reorder alerts were added (FR-04)
  - receive now always writes the controlled ledger
- **The expiry job** is a command: `flask --app app run-expiry`. Schedule it daily at 00:15 with cron (`15 0 * * *`) or Windows Task Scheduler.
