PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS products (
 id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS marketplaces (
 id TEXT PRIMARY KEY, name TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS listings (
 id INTEGER PRIMARY KEY,
 product_id INTEGER NOT NULL REFERENCES products(id),
 marketplace_id TEXT NOT NULL REFERENCES marketplaces(id),
 external_id TEXT NOT NULL,
 UNIQUE(marketplace_id, external_id)
);
CREATE TABLE IF NOT EXISTS receipts (
 id INTEGER PRIMARY KEY,
 product_id INTEGER NOT NULL REFERENCES products(id),
 date TEXT NOT NULL,
 quantity INTEGER NOT NULL CHECK(quantity > 0),
 unit_cost INTEGER NOT NULL CHECK(unit_cost >= 0)
);
CREATE TABLE IF NOT EXISTS sales (
 id INTEGER PRIMARY KEY,
 product_id INTEGER NOT NULL REFERENCES products(id),
 marketplace_id TEXT NOT NULL REFERENCES marketplaces(id),
 date TEXT NOT NULL,
 quantity INTEGER NOT NULL CHECK(quantity > 0),
 unit_price INTEGER NOT NULL CHECK(unit_price >= 0)
);
CREATE TABLE IF NOT EXISTS expenses (
 id INTEGER PRIMARY KEY,
 sale_id INTEGER NOT NULL REFERENCES sales(id),
 category TEXT NOT NULL CHECK(category IN ('commission', 'logistics', 'advertising')),
 amount INTEGER NOT NULL CHECK(amount >= 0),
 UNIQUE(sale_id, category)
);
CREATE TABLE IF NOT EXISTS allocations (
 sale_id INTEGER NOT NULL REFERENCES sales(id),
 receipt_id INTEGER NOT NULL REFERENCES receipts(id),
 quantity INTEGER NOT NULL CHECK(quantity > 0),
 PRIMARY KEY(sale_id, receipt_id)
);
CREATE INDEX IF NOT EXISTS receipts_fifo ON receipts(product_id, date, id);
CREATE INDEX IF NOT EXISTS sales_period ON sales(date, id);
