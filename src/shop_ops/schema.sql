CREATE EXTENSION IF NOT EXISTS vector;

DROP TABLE IF EXISTS doc_chunks, order_items, orders, stock, products, stores CASCADE;

CREATE TABLE doc_chunks (
    id        text PRIMARY KEY,          -- ví dụ: doi-tra#thoi-han
    doc       text NOT NULL,
    heading   text NOT NULL,
    content   text NOT NULL,
    norm      text NOT NULL,             -- chữ thường, bỏ dấu, dùng cho tìm từ khoá
    tsv       tsvector GENERATED ALWAYS AS (to_tsvector('simple', norm)) STORED,
    embedding vector(1024) NOT NULL
);
CREATE INDEX ON doc_chunks USING gin (tsv);

CREATE TABLE stores   (id int PRIMARY KEY, name text NOT NULL, city text NOT NULL);
CREATE TABLE products (sku text PRIMARY KEY, name text NOT NULL, norm text NOT NULL, category text NOT NULL,
                       price int NOT NULL CHECK (price > 0));
CREATE TABLE stock    (sku text REFERENCES products, store_id int REFERENCES stores,
                       qty int NOT NULL CHECK (qty >= 0), PRIMARY KEY (sku, store_id));
CREATE TABLE orders   (id int PRIMARY KEY, store_id int NOT NULL REFERENCES stores, sold_on date NOT NULL,
                       status text NOT NULL CHECK (status IN ('completed', 'returned', 'cancelled')));
CREATE TABLE order_items (order_id int REFERENCES orders, sku text REFERENCES products,
                          qty int NOT NULL CHECK (qty > 0), unit_price int NOT NULL, PRIMARY KEY (order_id, sku));
CREATE INDEX ON orders (sold_on);

-- Nhật ký từng lượt agent gọi tool. Giữ lại khi seed lại dữ liệu.
CREATE TABLE IF NOT EXISTS tool_calls (
    id bigserial PRIMARY KEY, at timestamptz NOT NULL DEFAULT now(), tool text NOT NULL,
    args jsonb NOT NULL, ok boolean NOT NULL, ms real NOT NULL, rows int, error text
);

-- Tool chỉ dùng tài khoản này: đọc được dữ liệu, không sửa được gì.
DO $$ BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'shop_reader') THEN
        CREATE ROLE shop_reader LOGIN PASSWORD 'reader_local_only';
    END IF;
END $$;
GRANT SELECT ON doc_chunks, stores, products, stock, orders, order_items TO shop_reader;
ALTER ROLE shop_reader SET statement_timeout = '3s';
ALTER ROLE shop_reader SET default_transaction_read_only = on;
