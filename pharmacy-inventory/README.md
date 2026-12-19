# Medication Dispensing & Inventory System (`HC-CP-05`)

## Overview

This project implements the **Medication Dispensing & Inventory** workflow under **Pharmacy & Supply Chain (SD-04)** for **HC-CP-05**.

Patient safety is the overriding requirement. Stock is tracked by batch and expiry, dispensing follows First-Expiry-First-Out (FEFO), bedside administration verifies patient and medication details, stock movements are append-only, and controlled substances are monitored through a ledger, shift handovers and reconciliation.

The project integrates the pharmacy inventory business workflows with a Flask REST API and MySQL database. The implementation retains the relevant Sprint 1 business logic and extends it with Sprint 2 database-backed functionality.

## Features (F-01 to F-07)

- **F-01 Product Master:** Stores product details including `product_id`, `name`, `form`, `strength`, `controlled_schedule`, `standard_unit` and barcode mappings.
- **F-02 Batch and Stock:** Tracks stock by batch, including lot number, expiry date, quantity, location and status. Stock movements are recorded as append-only entries.
- **F-03 Dispensing:** Dispenses medication against active orders using FEFO. Quarantined and expired batches are excluded.
- **F-04 Bedside Verification:** Verifies patient wristband, product barcode, dose, route and administration time. Any mismatch blocks administration without an override.
- **F-05 Expiry Management:** Identifies expired batches for quarantine and flags batches expiring within 30 days.
- **F-06 Controlled Substance Ledger:** Maintains running balances for controlled products and records shift handovers involving two different staff members.
- **F-07 Reconciliation:** Compares expected ledger balances with physical stock counts and records discrepancies.

## Key Business Rules (R-01 to R-07)

- **R-01:** Bedside verification must match patient, product, dose, route and the administration time window (±60 minutes). No override is allowed.
- **R-02:** Dispensing follows FEFO based on the earliest expiry date.
- **R-03:** Quarantined and expired batches must never be dispensed or administered.
- **R-04:** Controlled substance handover requires two different staff members.
- **R-05:** Stock variances are tracked by product and location. Controlled substance discrepancies are recorded.
- **R-06:** Stock movements are append-only. Corrections are recorded through new adjustment movements.
- **R-07:** Near-expiry batches are flagged within 30 days and remain dispensable until expired or quarantined.

### Default Configuration

| Setting | Value |
|---|---|
| Administration window | 60 minutes |
| Near-expiry period | 30 days |
| Expiry job time | 00:15 |
| Timezone | Asia/Kolkata |

## Technology Stack

- Python
- Flask 3.1.3
- Flask-SQLAlchemy 3.1.1
- SQLAlchemy 2.1.10
- Flask-Migrate 4.1.0
- Flask-CORS 6.0.5
- MySQL 8.4
- PyMySQL 1.2.4
- python-dotenv 1.2.4
- Pytest 9.2.0
- Postman

## Sprint 2 Architecture

The Flask application uses:

- Application factory pattern with `create_app()`.
- Blueprints to organize API endpoints.
- Separate Development, Testing and Production configuration classes.
- SQLAlchemy ORM for database operations.
- Flask-Migrate for database migrations.
- Flask-CORS for cross-origin requests.
- Environment variables loaded through `python-dotenv`.
- JSON error handlers for API errors.

## Database Models

The database includes the following main tables:

- `product`
- `product_barcode`
- `batch`
- `medication_order`
- `movement`
- `administration`
- `controlled_ledger`
- `discrepancy_case`
- `controlled_handover`

Relationships and constraints maintain data integrity across products, batches, orders, stock movements and controlled substance records.

## REST API Endpoints

Base URL: `http://127.0.0.1:5000/api/v1`

| Method | Endpoint | Description |
|---|---|---|
| GET | `/products` | Retrieve all products |
| GET | `/products/<product_id>` | Retrieve a product |
| POST | `/products` | Create a product |
| PUT | `/products/<product_id>` | Update a product |
| DELETE | `/products/<product_id>` | Delete a product |
| POST | `/receipts` | Receive stock |
| POST | `/dispense` | Dispense medication |
| POST | `/administrations/verify` | Verify bedside administration |
| GET | `/administrations/health` | Check administration API health |
| POST | `/batches/<batch_id>/adjust` | Adjust batch stock |
| POST | `/batches/<batch_id>/quarantine` | Quarantine a batch |
| POST | `/controlled/handover` | Record controlled substance handover |
| GET | `/reports/reconciliation` | Retrieve stock reconciliation report |
| GET | `/batches` | Retrieve batches |
| POST | `/products/<product_id>/barcodes` | Add a barcode to a product |
| GET | `/products/barcodes/<barcode>` | Look up a product by barcode |

The API uses JSON request and response bodies, appropriate HTTP status codes and JSON error responses.

## Project Structure

```text
pharmacy-inventory/
│
├── api/
├── bedside/
├── catalogue/
├── config/
├── controlled/
├── dispense/
├── expiry/
├── migrations/
├── reports/
├── sql/
├── stock/
├── tests/
│
├── app.py
├── extensions.py
├── models.py
├── storage.py
├── seed_db.py
├── sample_data.json
├── data.json
├── .env
├── .gitignore
└── README.md
```

## Setup and Installation

### 1. Clone the repository

```bash
git clone https://github.com/bootcamp-hackerearth/Batch-Nov-2026-05.git
cd Batch-Nov-2026-05/pharmacy-inventory
```

### 2. Create and activate a virtual environment

```bash
python -m venv venv
```

Windows PowerShell:

```powershell
.\venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```bash
pip install Flask==3.1.3 Flask-SQLAlchemy==3.1.1 Flask-Migrate==4.1.0 Flask-Cors==6.0.5 python-dotenv==1.2.4 SQLAlchemy==2.1.10 PyMySQL==1.2.4 pytest==9.2.0
```

### 4. Configure environment variables

Create a `.env` file in the project root:

```env
SECRET_KEY=your-secret-key
DATABASE_URL=mysql+pymysql://username:password@localhost/pharmacy_inventory
```

Replace the database username and password with your local MySQL credentials.

Do not commit the actual `.env` file or database credentials to Git.

### 5. Create the MySQL database

```sql
CREATE DATABASE pharmacy_inventory;
```

### 6. Apply database migrations

```bash
flask --app app:create_app db upgrade
```

### 7. Run the Flask application

```bash
flask --app app:create_app run
```

The API will be available at:

`http://127.0.0.1:5000`

The root endpoint returns an API running message.

## Expiry Job

The expiry management command can be executed using:

```bash
flask --app app:create_app run-expiry
```

The job checks batch expiry dates, quarantines expired batches and identifies batches nearing expiry. It is intended to run daily at 00:15 Asia/Kolkata time through a scheduled task.

## Testing

Run the project test suite using:

```bash
python -m pytest -q
```

Tests cover application functionality, API operations, validation, stock handling, dispensing, bedside verification and other business rules.

## API Testing

The REST API endpoints can be tested using the Postman collection:

**Pharmacy Inventory - Sprint 2**

The collection includes requests for product CRUD operations and other API functionalities.

## Database Migrations

Flask-Migrate is used to manage database schema changes.

Apply migrations:

```bash
flask --app app:create_app db upgrade
```

Check migration status:

```bash
flask --app app:create_app db current
```

Check for model changes:

```bash
flask --app app:create_app db check
```

## Project Objective

The objective is to develop a reliable medication dispensing and inventory management system that improves stock tracking, supports safe medication administration, manages controlled substances and maintains accurate inventory records.