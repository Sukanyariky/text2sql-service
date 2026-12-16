-- Synthetic data generator. A fixed seed means the same data every time.
SELECT setseed(0.42);

INSERT INTO suppliers (supplier_name, country, rating)
SELECT 'Supplier ' || LPAD(i::text, 2, '0'),
       (ARRAY['India', 'China', 'Vietnam', 'Germany', 'USA', 'Mexico'])[1 + floor(random() * 6)::int],
       round((2.5 + random() * 2.5)::numeric, 1)
FROM generate_series(1, 20) AS i;

INSERT INTO products (product_name, category, unit_cost, supplier_id)
SELECT t.name || ' Model ' || i,
       t.category,
       round((t.base_cost * (0.8 + random() * 0.4))::numeric, 2),
       1 + floor(random() * 20)::int
FROM generate_series(1, 60) AS i
JOIN (VALUES
    (0, 'Laptop', 'Electronics', 900), (1, 'Phone', 'Electronics', 600),
    (2, 'Tablet', 'Electronics', 400), (3, 'Monitor', 'Electronics', 250),
    (4, 'Keyboard', 'Accessories', 40), (5, 'Mouse', 'Accessories', 25),
    (6, 'Headphones', 'Accessories', 80), (7, 'Printer', 'Office', 200),
    (8, 'Router', 'Networking', 120), (9, 'Switch', 'Networking', 300)
) AS t (idx, name, category, base_cost) ON t.idx = i % 10;

INSERT INTO warehouses (warehouse_name, city, region) VALUES
    ('WH-BLR-01', 'Bangalore', 'South'), ('WH-MAA-01', 'Chennai', 'South'),
    ('WH-BOM-01', 'Mumbai', 'West'),     ('WH-PNQ-01', 'Pune', 'West'),
    ('WH-DEL-01', 'Delhi', 'North'),     ('WH-JAI-01', 'Jaipur', 'North'),
    ('WH-CCU-01', 'Kolkata', 'East'),    ('WH-BBI-01', 'Bhubaneswar', 'East');

INSERT INTO inventory (warehouse_id, product_id, quantity_on_hand, reorder_point)
SELECT w.warehouse_id, p.product_id,
       floor(random() * 500)::int,
       50 + floor(random() * 100)::int
FROM warehouses w CROSS JOIN products p;

WITH o AS (
    SELECT 1 + floor(random() * 60)::int              AS product_id,
           1 + floor(random() * 8)::int               AS warehouse_id,
           DATE '2025-01-01' + floor(random() * 700)::int AS order_date,
           7 + floor(random() * 21)::int              AS lead_days,
           floor(random() * 15)::int - 4              AS delay_days,   -- negative = early
           10 + floor(random() * 200)::int            AS quantity,
           random()                                   AS r
    FROM generate_series(1, 2000)
)
INSERT INTO purchase_orders
    (supplier_id, product_id, warehouse_id, order_date, expected_date,
     received_date, quantity, unit_price, status)
SELECT p.supplier_id, o.product_id, o.warehouse_id, o.order_date,
       o.order_date + o.lead_days,
       CASE WHEN o.r < 0.80 THEN o.order_date + o.lead_days + o.delay_days END,
       o.quantity, p.unit_cost,
       CASE WHEN o.r < 0.80 THEN 'received' WHEN o.r < 0.95 THEN 'open' ELSE 'cancelled' END
FROM o JOIN products p ON p.product_id = o.product_id;

WITH s AS (
    SELECT 1 + floor(random() * 8)::int               AS warehouse_id,
           1 + floor(random() * 60)::int              AS product_id,
           DATE '2025-01-01' + floor(random() * 700)::int AS ship_date,
           2 + floor(random() * 6)::int               AS transit_days,
           3 + floor(random() * 8)::int               AS late_days,
           1 + floor(random() * 20)::int              AS quantity,
           (ARRAY['North', 'South', 'East', 'West'])[1 + floor(random() * 4)::int] AS destination_region,
           (ARRAY['SwiftShip', 'RoadRunner Logistics', 'EastWind Cargo', 'Metro Freight'])
               [1 + floor(random() * 4)::int]         AS carrier,
           random()                                   AS r
    FROM generate_series(1, 5000)
)
INSERT INTO shipments
    (warehouse_id, product_id, ship_date, delivered_date, quantity,
     destination_region, carrier, status)
SELECT warehouse_id, product_id, ship_date,
       CASE WHEN r < 0.75 THEN ship_date + transit_days
            WHEN r < 0.90 THEN ship_date + transit_days + late_days
       END,
       quantity, destination_region, carrier,
       CASE WHEN r < 0.75 THEN 'delivered' WHEN r < 0.90 THEN 'delayed' ELSE 'in_transit' END
FROM s;

ANALYZE;   -- refresh statistics so PostgreSQL plans queries well