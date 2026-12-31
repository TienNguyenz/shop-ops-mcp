"""FastAPI: MCP qua HTTP ở /mcp, kèm trang kiểm sức khoẻ và số liệu gọi tool.
Chạy: uvicorn shop_ops.api:app --host 127.0.0.1 --port 8010. Chưa có đăng nhập nên chỉ mở trên máy."""
from fastapi import FastAPI, HTTPException

from . import db
from .server import mcp

mcp_app = mcp.http_app(path="/mcp")
app = FastAPI(title="shop-ops-mcp", lifespan=mcp_app.lifespan)


@app.get("/health")
def health() -> dict:
    try:
        with db.reader() as conn:
            return {"ok": True, "doc_chunks": conn.execute("SELECT count(*) AS n FROM doc_chunks").fetchone()["n"]}
    except Exception:
        raise HTTPException(503, "Chưa kết nối được database")


@app.get("/stats")
def stats() -> list[dict]:
    """Mỗi tool: số lượt gọi, số lượt lỗi, thời gian trung vị và p95 (ms)."""
    with db.writer() as conn:
        return conn.execute(
            """SELECT tool, count(*)::int AS calls, (count(*) FILTER (WHERE NOT ok))::int AS errors,
                      round(percentile_cont(0.5) WITHIN GROUP (ORDER BY ms)::numeric, 1)::float AS p50_ms,
                      round(percentile_cont(0.95) WITHIN GROUP (ORDER BY ms)::numeric, 1)::float AS p95_ms
               FROM tool_calls GROUP BY tool ORDER BY calls DESC""").fetchall()


app.mount("/", mcp_app)
