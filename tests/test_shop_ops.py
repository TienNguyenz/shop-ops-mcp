import json

import psycopg
import pytest
from fastmcp import Client
from fastmcp.exceptions import ToolError

from shop_ops import db, seed, server
from shop_ops.text import DIM, embed, normalize, tokens


@pytest.fixture(scope="session", autouse=True)
def data():
    seed.main()


async def call(tool, **args):
    async with Client(server.mcp) as c:
        return json.loads((await c.call_tool(tool, args)).content[0].text)


def test_normalize_vietnamese():
    assert normalize("Đổi TRẢ, Quà!") == "doi tra qua"
    assert tokens("phí ship") == tokens("phi ship")
    assert tokens("???") == []


def test_embedding_understands_synonyms():
    q, near, far = embed(["mua bao nhiêu thì được freeship", "Miễn phí vận chuyển cho đơn từ 500.000 đồng", "Giặt váy bằng nước lạnh"])
    assert len(q) == DIM
    assert sum(a * b for a, b in zip(q, near)) > sum(a * b for a, b in zip(q, far))


async def test_tools_are_read_only():
    async with Client(server.mcp) as c:
        tools = await c.list_tools()
    assert {t.name for t in tools} == {"search_policy", "get_stock", "sales_summary"}
    assert all(t.annotations.read_only_hint for t in tools)


async def test_search_with_and_without_accents():
    a = await call("search_policy", query="phí giao hàng ngoại tỉnh")
    b = await call("search_policy", query="phi giao hang ngoai tinh")
    assert a["results"][0]["id"] == b["results"][0]["id"] == "giao-hang#phi"
    assert "35.000" in a["results"][0]["content"]


async def test_search_says_not_found():
    assert await call("search_policy", query="xyz qwerty zzzz") == {"found": False, "results": []}


async def test_stock_by_name_sku_and_city():
    by_name = await call("get_stock", product="tui tote")
    by_sku = await call("get_stock", product="tx01")
    assert by_name == by_sku and len(by_name["stock"]) == 4
    hn = await call("get_stock", product="TX01", store="ha noi")
    assert [r["store"] for r in hn["stock"]] == ["Cầu Giấy"]
    assert (await call("get_stock", product="máy giặt"))["found"] is False


async def test_sales_total_matches_raw_sql_and_every_grouping():
    with db.reader() as conn:
        want = conn.execute("""SELECT sum(i.qty * i.unit_price)::bigint AS n FROM order_items i JOIN orders o ON o.id = i.order_id
                               WHERE o.status = 'completed' AND o.sold_on >= '2026-11-01' AND o.sold_on < '2026-12-01'""").fetchone()["n"]
    for g in ("store", "product", "category", "month"):
        got = await call("sales_summary", date_from="2026-11-01", date_to="2026-11-30", group_by=g)
        assert got["total_revenue"] == want > 0


@pytest.mark.parametrize("tool,args", [
    ("sales_summary", {"date_from": "2026-12-01", "date_to": "2026-11-01"}),
    ("sales_summary", {"date_from": "2026-11-01", "date_to": "2026-11-30", "group_by": "1; DROP TABLE orders"}),
    ("search_policy", {"query": "đổi trả", "limit": 99}),
])
async def test_bad_input_is_rejected(tool, args):
    with pytest.raises(ToolError):
        await call(tool, **args)


async def test_sql_in_product_name_is_just_text():
    assert (await call("get_stock", product="'; DROP TABLE stock; --"))["found"] is False
    assert (await call("get_stock", product="TX01"))["found"] is True


def test_reader_account_cannot_write():
    # Tắt cả chế độ chỉ đọc của phiên: quyền trên bảng vẫn phải chặn
    with db.reader() as conn:
        conn.execute("SET default_transaction_read_only = off")
        conn.commit()
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            conn.execute("DELETE FROM orders")


async def test_calls_are_logged_even_when_they_fail(monkeypatch):
    def last():
        with db.writer() as conn:
            return conn.execute("SELECT * FROM tool_calls ORDER BY id DESC LIMIT 1").fetchone()
    await call("get_stock", product="TX01")
    assert last()["tool"] == "get_stock" and last()["ok"] and last()["rows"] == 4
    monkeypatch.setattr(server.queries, "stock", lambda *a: 1 / 0)
    with pytest.raises(ToolError) as e:
        await call("get_stock", product="TX01")
    assert "ZeroDivision" not in str(e.value) and "ZeroDivision" in last()["error"]
