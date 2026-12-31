"""Hai kết nối tách riêng: `reader` cho tool (chỉ đọc), `writer` cho nạp dữ liệu và ghi nhật ký."""
import os

import psycopg
from pgvector.psycopg import register_vector
from psycopg.rows import dict_row

WRITER_URL = os.environ.get("SHOP_DB_URL", "postgresql://shop:shop_local_only@127.0.0.1:5544/shop")
READER_URL = os.environ.get("SHOP_DB_READONLY_URL", "postgresql://shop_reader:reader_local_only@127.0.0.1:5544/shop")


def reader() -> psycopg.Connection:
    conn = psycopg.connect(READER_URL, row_factory=dict_row, connect_timeout=5)
    register_vector(conn)
    return conn


def writer() -> psycopg.Connection:
    return psycopg.connect(WRITER_URL, row_factory=dict_row, connect_timeout=5)
