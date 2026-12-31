"""Nạp lại toàn bộ dữ liệu giả. Chạy: python -m shop_ops.seed"""
import random
import re
from datetime import date, timedelta
from pathlib import Path

from pgvector import Vector
from pgvector.psycopg import register_vector

from .db import writer
from .text import embed, normalize

ROOT = Path(__file__).resolve().parents[2]
STORES = [(1, "Nguyễn Trãi", "Hồ Chí Minh"), (2, "Lê Văn Sỹ", "Hồ Chí Minh"), (3, "Cầu Giấy", "Hà Nội"), (4, "Hải Châu", "Đà Nẵng")]
PRODUCTS = [("TX01", "Túi tote da Linh Đan", "túi", 890_000), ("TX02", "Túi đeo chéo mini An Nhiên", "túi", 650_000),
            ("TX03", "Túi kẹp nách Hạ Vy", "túi", 720_000), ("BL01", "Balo laptop Minh Khôi", "balo", 990_000),
            ("VI01", "Ví da gấp ba Bảo Châu", "ví", 390_000), ("VI02", "Ví dài khóa kéo Thu An", "ví", 450_000),
            ("GI01", "Giày búp bê Mộc Trà", "giày", 590_000), ("GI02", "Sandal quai mảnh Nhã Uyên", "giày", 520_000),
            ("AO01", "Áo sơ mi lụa Thanh Hà", "áo", 480_000), ("VA01", "Váy hoa nhí Diệu Hiền", "váy", 690_000)]
FIRST_DAY, DAYS = date(2026, 10, 1), 92  # quý 4/2026


def read_chunks() -> list[tuple[str, str, str, str]]:
    out = []
    for f in sorted((ROOT / "data" / "policies").glob("*.md")):
        text = f.read_text(encoding="utf-8")
        doc = re.match(r"# (.+)", text)[1].strip()
        for h, anchor, body in re.findall(r"^## (.+?) \{#([\w-]+)\}\n(.+?)(?=^## |\Z)", text, re.M | re.S):
            out.append((f"{f.stem}#{anchor}", doc, h, body.strip()))
    return out


def main() -> dict[str, int]:
    rnd = random.Random(2026)
    chunks = read_chunks()
    vectors = embed([f"{d}. {h}. {b}" for _, d, h, b in chunks])
    with writer() as conn:
        conn.execute((Path(__file__).parent / "schema.sql").read_text(encoding="utf-8"))
        register_vector(conn)
        cur = conn.cursor()
        cur.executemany("INSERT INTO doc_chunks (id, doc, heading, content, norm, embedding) VALUES (%s,%s,%s,%s,%s,%s)",
                        [(i, d, h, b, normalize(f"{d} {h} {b}"), Vector(v)) for (i, d, h, b), v in zip(chunks, vectors)])
        cur.executemany("INSERT INTO stores VALUES (%s,%s,%s)", STORES)
        cur.executemany("INSERT INTO products VALUES (%s,%s,%s,%s,%s)", [(s, n, normalize(n), c, p) for s, n, c, p in PRODUCTS])
        cur.executemany("INSERT INTO stock VALUES (%s,%s,%s)",
                        [(p[0], s[0], rnd.choice([0, 0, 2, 3, 5, 8, 12, 20])) for p in PRODUCTS for s in STORES])
        orders, items = [], []
        for d in range(DAYS):
            for s in STORES:
                for _ in range(rnd.randint(0, 3)):
                    oid = len(orders) + 1
                    orders.append((oid, s[0], FIRST_DAY + timedelta(d), rnd.choices(["completed", "returned", "cancelled"], [90, 5, 5])[0]))
                    items += [(oid, p[0], rnd.randint(1, 2), p[3]) for p in rnd.sample(PRODUCTS, rnd.randint(1, 3))]
        cur.executemany("INSERT INTO orders VALUES (%s,%s,%s,%s)", orders)
        cur.executemany("INSERT INTO order_items VALUES (%s,%s,%s,%s)", items)
    return {"doc_chunks": len(chunks), "orders": len(orders), "order_items": len(items)}


if __name__ == "__main__":
    print(main())
