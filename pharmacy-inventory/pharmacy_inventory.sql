CREATE DATABASE pharmacy_inventory;
USE pharmacy_inventory;

-- TABLE PRODUCTS 

CREATE TABLE products (
    product_id VARCHAR(20) PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    form VARCHAR(30) NOT NULL,
    strength VARCHAR(30) NOT NULL,
    standard_unit VARCHAR(20) NOT NULL,
    controlled_schedule VARCHAR(10) DEFAULT 'none'
);

-- TABLE PRODUCT BARCODES 

CREATE TABLE product_barcodes (
    barcode VARCHAR(100) PRIMARY KEY,
    product_id VARCHAR(20) NOT NULL,
    symbology VARCHAR(30) DEFAULT 'local',

    FOREIGN KEY (product_id)
        REFERENCES products(product_id)
);
INSERT INTO products
(product_id, name, form, strength, standard_unit, controlled_schedule)
VALUES
('P001', 'Paracetamol', 'tablet', '500mg', 'tablet', 'none'),
('P002', 'Amoxicillin', 'tablet', '250mg', 'tablet', 'none'),
('P003', 'Ceftriaxone', 'injection', '1g', 'ml', 'none'),
('P004', 'Cough Syrup', 'syrup', '100ml', 'ml', 'none'),
('P005', 'Morphine', 'injection', '10mg', 'ml', 'X'),
('P006', 'Diazepam', 'tablet', '5mg', 'tablet', 'H1');

INSERT INTO product_barcodes
(barcode, product_id, symbology)
VALUES
('8901001', 'P001', 'local'),
('8901002', 'P002', 'local'),
('8901003', 'P003', 'local'),
('8901004', 'P004', 'local'),
('HOSP-P004', 'P004', 'local'),
('8901005', 'P005', 'local'),
('8901006', 'P006', 'local');

-- JOINING BOTH TABLES(PRODUCTS AND PRODUCT BARCODES) 

SELECT
    p.product_id,
    p.name,
    p.form,
    p.strength,
    pb.barcode
FROM products p
INNER JOIN product_barcodes pb
ON p.product_id = pb.product_id;

-- TABLE BATCHES

CREATE TABLE batches (
    batch_id VARCHAR(20) PRIMARY KEY,
    product_id VARCHAR(20) NOT NULL,
    lot_number VARCHAR(50) NOT NULL,
    expiry_date DATE NOT NULL,
    quantity_on_hand INT NOT NULL,
    location VARCHAR(50) NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'available',
    received_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    note TEXT,

    FOREIGN KEY (product_id)
        REFERENCES products(product_id),

    CHECK (quantity_on_hand >= 0)
);

INSERT INTO batches
(batch_id, product_id, lot_number, expiry_date,
 quantity_on_hand, location, status, note)
VALUES
('B001', 'P001', 'PCM-A', DATE_ADD(CURDATE(), INTERVAL 60 DAY), 100, 'PHARMACY', 'available', ''),
('B002', 'P001', 'PCM-B', DATE_ADD(CURDATE(), INTERVAL 200 DAY), 100, 'PHARMACY', 'available', ''),
('B003', 'P001', 'PCM-C', DATE_ADD(CURDATE(), INTERVAL 20 DAY), 40, 'WARD-A', 'near_expiry', ''),
('B004', 'P002', 'AMX-A', DATE_ADD(CURDATE(), INTERVAL 120 DAY), 80, 'PHARMACY', 'available', ''),
('B005', 'P003', 'CEF-A', DATE_ADD(CURDATE(), INTERVAL 90 DAY), 50, 'PHARMACY', 'available', ''),
('B006', 'P004', 'SYR-A', DATE_ADD(CURDATE(), INTERVAL 150 DAY), 30, 'WARD-B', 'available', ''),
('B007', 'P005', 'MOR-A', DATE_ADD(CURDATE(), INTERVAL 300 DAY), 20, 'VAULT', 'available', ''),
('B008', 'P006', 'DIA-A', DATE_ADD(CURDATE(), INTERVAL 250 DAY), 30, 'VAULT', 'available', '');

-- TABLE MEDICATION ORDERS

CREATE TABLE medication_orders (
    order_id VARCHAR(30) PRIMARY KEY,
    patient_id VARCHAR(30) NOT NULL,
    product_id VARCHAR(20) NOT NULL,
    dose DECIMAL(10,2) NOT NULL,
    unit VARCHAR(20) NOT NULL,
    route VARCHAR(30) NOT NULL,
    scheduled_time DATETIME NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'active',

    FOREIGN KEY (product_id)
        REFERENCES products(product_id),

    CHECK (dose > 0)
);

INSERT INTO medication_orders
(order_id, patient_id, product_id, dose, unit, route, scheduled_time, status)
VALUES
('ORD-001', 'PAT-001', 'P001', 1, 'tablet', 'oral', NOW(), 'active'),
('ORD-002', 'PAT-002', 'P002', 1, 'tablet', 'oral', NOW(), 'active'),
('ORD-003', 'PAT-003', 'P003', 2, 'ml', 'IV', NOW(), 'active'),
('ORD-004', 'PAT-004', 'P005', 1, 'ml', 'IV', NOW(), 'active'),
('ORD-005', 'PAT-005', 'P004', 10, 'ml', 'oral', NOW(), 'active'),
('ORD-006', 'PAT-006', 'P001', 1, 'tablet', 'oral',
 DATE_ADD(NOW(), INTERVAL 180 MINUTE), 'active');
 
-- STOCK MOVEMENT 

CREATE TABLE stock_movements (
    movement_id VARCHAR(20) PRIMARY KEY,
    batch_id VARCHAR(20) NOT NULL,
    product_id VARCHAR(20) NOT NULL,
    movement_type VARCHAR(30) NOT NULL,
    quantity DECIMAL(10,2) NOT NULL,
    reason VARCHAR(255),
    order_id VARCHAR(30),
    actor_id VARCHAR(50) NOT NULL,
    movement_time DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (batch_id)
        REFERENCES batches(batch_id),

    FOREIGN KEY (product_id)
        REFERENCES products(product_id),

    FOREIGN KEY (order_id)
        REFERENCES medication_orders(order_id),

    CHECK (quantity > 0)
);

INSERT INTO stock_movements
(movement_id, batch_id, product_id, movement_type,
 quantity, reason, order_id, actor_id)
VALUES
('M001', 'B001', 'P001', 'receive', 100, 'Sample stock', NULL, 'sample-data'),
('M002', 'B002', 'P001', 'receive', 100, 'Sample stock', NULL, 'sample-data'),
('M003', 'B003', 'P001', 'receive', 40, 'Sample stock', NULL, 'sample-data'),
('M004', 'B004', 'P002', 'receive', 80, 'Sample stock', NULL, 'sample-data'),
('M005', 'B005', 'P003', 'receive', 50, 'Sample stock', NULL, 'sample-data'),
('M006', 'B006', 'P004', 'receive', 30, 'Sample stock', NULL, 'sample-data'),
('M007', 'B007', 'P005', 'receive', 20, 'Sample stock', NULL, 'sample-data'),
('M008', 'B008', 'P006', 'receive', 30, 'Sample stock', NULL, 'sample-data');

-- TABLE ADMIN

CREATE TABLE administrations (
    admin_id VARCHAR(36) PRIMARY KEY,
    order_id VARCHAR(30) NOT NULL,
    batch_id VARCHAR(20),
    scanned_patient_id VARCHAR(30) NOT NULL,
    scanned_barcode VARCHAR(100) NOT NULL,
    result VARCHAR(20) NOT NULL,
    block_reason VARCHAR(100),
    administered_at DATETIME NOT NULL,

    FOREIGN KEY (order_id)
        REFERENCES medication_orders(order_id),

    FOREIGN KEY (batch_id)
        REFERENCES batches(batch_id),

    CHECK (result IN ('blocked', 'administered'))
);

INSERT INTO administrations
(admin_id, order_id, batch_id, scanned_patient_id,
 scanned_barcode, result, block_reason, administered_at)
VALUES
(
    UUID(),
    'ORD-001',
    'B001',
    'PAT-001',
    '8901001',
    'administered',
    NULL,
    NOW()
);

-- CONTROLLED LEDGER 

CREATE TABLE controlled_ledger (
    entry_id VARCHAR(36) PRIMARY KEY,
    product_id VARCHAR(20) NOT NULL,
    location VARCHAR(50) NOT NULL,
    movement_id VARCHAR(20) NOT NULL,
    quantity DECIMAL(10,2) NOT NULL,
    running_balance DECIMAL(10,2) NOT NULL,
    entry_time DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (product_id)
        REFERENCES products(product_id),

    FOREIGN KEY (movement_id)
        REFERENCES stock_movements(movement_id),

    CHECK (running_balance >= 0)
);

INSERT INTO controlled_ledger
(entry_id, product_id, location, movement_id,
 quantity, running_balance, entry_time)
VALUES
(
    UUID(),
    'P005',
    'VAULT',
    'M007',
    20,
    20,
    NOW()
);

-- CONTROLLED HANDOVERS

CREATE TABLE controlled_handovers (
    handover_id VARCHAR(36) PRIMARY KEY,
    location VARCHAR(50) NOT NULL,
    staff_1 VARCHAR(100) NOT NULL,
    staff_2 VARCHAR(100) NOT NULL,
    handover_time DATETIME NOT NULL,
    discrepancy_count INT NOT NULL DEFAULT 0,

    CHECK (staff_1 <> staff_2),
    CHECK (discrepancy_count >= 0)
);

-- HANDOVER COUNTS

CREATE TABLE handover_counts (
    handover_id VARCHAR(36) NOT NULL,
    product_id VARCHAR(20) NOT NULL,
    counted DECIMAL(10,2) NOT NULL,

    PRIMARY KEY (handover_id, product_id),

    FOREIGN KEY (handover_id)
        REFERENCES controlled_handovers(handover_id),

    FOREIGN KEY (product_id)
        REFERENCES products(product_id),

    CHECK (counted >= 0)
);

SET @handover_id = UUID();
INSERT INTO controlled_handovers
(handover_id, location, staff_1, staff_2,
 handover_time, discrepancy_count)
VALUES
(@handover_id, 'VAULT', 'Staff A', 'Staff B', NOW(), 0);
INSERT INTO handover_counts
(handover_id, product_id, counted)
VALUES
(@handover_id, 'P005', 18),
(@handover_id, 'P006', 30);

-- TABLE DISCREPANCIES

CREATE TABLE discrepancies (
    case_id VARCHAR(36) PRIMARY KEY,
    product_id VARCHAR(20) NOT NULL,
    location VARCHAR(50) NOT NULL,
    ledger DECIMAL(10,2) NOT NULL,
    counted DECIMAL(10,2) NOT NULL,
    variance DECIMAL(10,2) NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'open',

    FOREIGN KEY (product_id)
        REFERENCES products(product_id),

    CHECK (counted >= 0),
    CHECK (ledger >= 0),
    CHECK (variance = counted - ledger),
    CHECK (status IN ('open', 'resolved'))
);

INSERT INTO discrepancies
(case_id, product_id, location, ledger, counted, variance, status)
VALUES
('D001', 'P005', 'VAULT', 20, 18, -2, 'open');

SHOW TABLES;