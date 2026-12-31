"""Truy vấn tồn kho và doanh số. Câu SQL viết sẵn, agent chỉ được truyền tham số, không được gửi SQL."""
from datetime import date
from typing import Literal

from .text import normalize

GroupBy = Literal["store", "product", "category", "month"]
_GROUP = {"store": "st.name", "product": "p.name", "category": "p.category", "month": "to_char(o.sold_on, 'YYYY-MM')"}


def stock(conn, product: str, store: str | None = None) -> list[dict]:
    words = normalize(product).split()
    if not words:
        return []
    rows = conn.execute(
        """SELECT p.sku, p.name AS product, p.price, st.name AS store, st.city, s.qty, p.norm
           FROM stock s JOIN products p USING (sku) JOIN stores st ON st.id = s.store_id
           WHERE lower(p.sku) = lower(%s) OR string_to_array(p.norm, ' ') @> %s::text[]
           ORDER BY p.sku, st.id""", (product.strip(), words)).fetchall()
    want = normalize(store or "")
    return [{k: v for k, v in r.items() if k != "norm"} for r in rows
            if want in normalize(r["store"]) or want in normalize(r["city"])]


def sales(conn, date_from: date, date_to: date, group_by: GroupBy) -> list[dict]:
    """Doanh thu chỉ tính đơn completed: đơn bị trả hoặc hủy không tính."""
    return conn.execute(
        f"""SELECT {_GROUP[group_by]} AS "group", count(DISTINCT o.id)::int AS orders, sum(i.qty)::int AS units,
                   sum(i.qty * i.unit_price)::bigint AS revenue
            FROM orders o JOIN order_items i ON i.order_id = o.id JOIN products p USING (sku) JOIN stores st ON st.id = o.store_id
            WHERE o.status = 'completed' AND o.sold_on BETWEEN %s AND %s
            GROUP BY 1 ORDER BY revenue DESC, 1""", (date_from, date_to)).fetchall()
