
CREATE TABLE product (
    product_id VARCHAR(20) PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    form VARCHAR(30) NOT NULL,
    strength VARCHAR(50) NOT NULL,
    controlled_schedule VARCHAR(20),
    standard_unit VARCHAR(30) NOT NULL
);

CREATE TABLE product_barcode (
    barcode VARCHAR(100) PRIMARY KEY,
    product_id VARCHAR(20) NOT NULL,
    symbology VARCHAR(20) NOT NULL,
    FOREIGN KEY (product_id) REFERENCES product(product_id),
    CHECK (symbology IN ('GTIN-14', 'GS1-128', 'local'))
);

CREATE TABLE batch (
    batch_id VARCHAR(36) PRIMARY KEY,
    product_id VARCHAR(20) NOT NULL,
    lot_number VARCHAR(50) NOT NULL,
    expiry_date DATE NOT NULL,
    quantity_on_hand DECIMAL(12,2) NOT NULL,
    location VARCHAR(50) NOT NULL,
    status VARCHAR(20) NOT NULL,
    received_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (product_id) REFERENCES product(product_id),
    CHECK (quantity_on_hand >= 0),
    CHECK (status IN ('available', 'quarantined', 'near_expiry', 'empty'))
);

CREATE TABLE medication_order (
    order_id VARCHAR(30) PRIMARY KEY,
    patient_id VARCHAR(30) NOT NULL,
    product_id VARCHAR(20) NOT NULL,
    dose DECIMAL(10,2) NOT NULL,
    unit VARCHAR(30) NOT NULL,
    route VARCHAR(30) NOT NULL,
    scheduled_time TIMESTAMP NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'active',
    FOREIGN KEY (product_id) REFERENCES product(product_id),
    CHECK (status IN ('active', 'completed', 'cancelled'))
);

CREATE TABLE movement (
    movement_id VARCHAR(36) PRIMARY KEY,
    reason VARCHAR(255),
    batch_id VARCHAR(36) NOT NULL,
    type VARCHAR(20) NOT NULL,
    quantity DECIMAL(12,2) NOT NULL,
    order_id VARCHAR(30),
    actor_id VARCHAR(50) NOT NULL,
    `at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (batch_id) REFERENCES batch(batch_id),
    FOREIGN KEY (order_id) REFERENCES medication_order(order_id),
    CHECK (type IN ('receive', 'issue', 'dispense', 'administer', 'return', 'waste', 'adjust')),
    CHECK (quantity <> 0 OR type = 'administer')
);

CREATE TABLE administration (
    admin_id VARCHAR(36) PRIMARY KEY,
    order_id VARCHAR(30) NOT NULL,
    batch_id VARCHAR(36),
    scanned_patient_id VARCHAR(30) NOT NULL,
    scanned_barcode VARCHAR(100) NOT NULL,
    result VARCHAR(20) NOT NULL,
    block_reason VARCHAR(255),
    `at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (order_id) REFERENCES medication_order(order_id),
    FOREIGN KEY (batch_id) REFERENCES batch(batch_id),
    CHECK (result IN ('administered', 'blocked'))
);

CREATE TABLE controlled_ledger (
    entry_id VARCHAR(36) PRIMARY KEY,
    product_id VARCHAR(20) NOT NULL,
    location VARCHAR(50) NOT NULL,
    movement_id VARCHAR(36) NOT NULL UNIQUE,
    running_balance DECIMAL(12,2) NOT NULL,
    FOREIGN KEY (product_id) REFERENCES product(product_id),
    FOREIGN KEY (movement_id) REFERENCES movement(movement_id)
);

CREATE TABLE discrepancy_case (
    case_id VARCHAR(36) PRIMARY KEY,
    product_id VARCHAR(20) NOT NULL,
    location VARCHAR(50) NOT NULL,
    expected DECIMAL(12,2) NOT NULL,
    counted DECIMAL(12,2) NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'open',
    opened_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (product_id) REFERENCES product(product_id),
    CHECK (status IN ('open', 'closed'))
);

CREATE TABLE controlled_handover (
    handover_id VARCHAR(36) PRIMARY KEY,
    product_id VARCHAR(20) NOT NULL,
    location VARCHAR(50) NOT NULL,
    staff_1 VARCHAR(50) NOT NULL,
    staff_2 VARCHAR(50) NOT NULL,
    expected DECIMAL(12,2) NOT NULL,
    counted DECIMAL(12,2) NOT NULL,
    variance DECIMAL(12,2) NOT NULL,
    `at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (product_id) REFERENCES product(product_id)
);
