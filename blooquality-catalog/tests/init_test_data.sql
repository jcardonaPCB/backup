CREATE TABLE IF NOT EXISTS tenant_data.test_products (
    id          SERIAL        PRIMARY KEY,
    name        TEXT          NOT NULL,
    category    TEXT,
    price       NUMERIC(10,2),
    stock       INTEGER,
    created_at  TIMESTAMP     DEFAULT NOW()
);

INSERT INTO tenant_data.test_products (name, category, price, stock, created_at) VALUES
    ('Product A', 'Electronics',  99.99,  50, NOW()),
    ('Product B', 'Clothing',     29.99, 100, NOW()),
    ('Product C', 'Electronics', 149.99,  25, NOW()),
    ('Product D', 'Books',         9.99, 200, NOW()),
    ('Product E', 'Clothing',     49.99,  75, NOW());
