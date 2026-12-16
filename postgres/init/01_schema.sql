-- Synthetic supply-chain schema. ALL DATA IN THIS DATABASE IS FAKE.

CREATE TABLE suppliers (
    supplier_id   SERIAL PRIMARY KEY,
    supplier_name TEXT NOT NULL,
    country       TEXT NOT NULL,
    rating        NUMERIC(2,1) NOT NULL          -- 1.0 to 5.0
);

CREATE TABLE products (
    product_id   SERIAL PRIMARY KEY,
    product_name TEXT NOT NULL,
    category     TEXT NOT NULL,
    unit_cost    NUMERIC(10,2) NOT NULL,
    supplier_id  INT NOT NULL REFERENCES suppliers (supplier_id)
);

CREATE TABLE warehouses (
    warehouse_id   SERIAL PRIMARY KEY,
    warehouse_name TEXT NOT NULL,
    city           TEXT NOT NULL,
    region         TEXT NOT NULL
);

CREATE TABLE inventory (
    warehouse_id     INT NOT NULL REFERENCES warehouses (warehouse_id),
    product_id       INT NOT NULL REFERENCES products (product_id),
    quantity_on_hand INT NOT NULL,
    reorder_point    INT NOT NULL,
    PRIMARY KEY (warehouse_id, product_id)
);

CREATE TABLE purchase_orders (
    po_id         SERIAL PRIMARY KEY,
    supplier_id   INT NOT NULL REFERENCES suppliers (supplier_id),
    product_id    INT NOT NULL REFERENCES products (product_id),
    warehouse_id  INT NOT NULL REFERENCES warehouses (warehouse_id),
    order_date    DATE NOT NULL,
    expected_date DATE NOT NULL,
    received_date DATE,                          -- NULL = not received yet
    quantity      INT NOT NULL,
    unit_price    NUMERIC(10,2) NOT NULL,
    status        TEXT NOT NULL                  -- 'received', 'open', 'cancelled'
);

CREATE TABLE shipments (
    shipment_id        SERIAL PRIMARY KEY,
    warehouse_id       INT NOT NULL REFERENCES warehouses (warehouse_id),
    product_id         INT NOT NULL REFERENCES products (product_id),
    ship_date          DATE NOT NULL,
    delivered_date     DATE,                     -- NULL = still in transit
    quantity           INT NOT NULL,
    destination_region TEXT NOT NULL,
    carrier            TEXT NOT NULL,
    status             TEXT NOT NULL             -- 'delivered', 'delayed', 'in_transit'
);