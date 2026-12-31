"""MCP Server. Chạy cho Claude Code / Claude Desktop: python -m shop_ops.server"""
import logging
import time
from datetime import date
from typing import Annotated

from fastmcp import FastMCP
from fastmcp.exceptions import ToolError
from mcp.types import ToolAnnotations
from psycopg.types.json import Jsonb
from pydantic import Field

from . import db, queries
from .search import search

log = logging.getLogger("shop_ops")
READ_ONLY = ToolAnnotations(readOnlyHint=True, openWorldHint=False)

mcp = FastMCP("shop-ops", instructions=(
    "Trợ lý cho nhân viên shop thời trang. Câu hỏi về quy định: gọi search_policy và ghi id nguồn trong câu trả lời. "
    "search_policy trả về các đoạn GẦN NGHĨA nhất, chưa chắc trả lời đúng câu hỏi. Nếu found=false hoặc không đoạn nào nói thẳng "
    "tới điều được hỏi thì nói là tài liệu không có thông tin, đừng suy ra từ đoạn gần giống. "
    "Số tồn kho và doanh thu phải lấy từ tool, không tự ước lượng."))


def _logged(tool: str, args: dict, run):
    """Chạy tool rồi ghi một dòng nhật ký. Ghi nhật ký hỏng thì vẫn trả kết quả cho agent."""
    t0, rows, error = time.perf_counter(), None, None
    try:
        with db.reader() as conn:
            out = run(conn)
        rows = len(out)
        return out
    except ToolError as e:
        error = str(e)
        raise
    except Exception as e:
        error = f"{type(e).__name__}: {e}"
        log.exception("Tool %s lỗi", tool)
        raise ToolError("Không lấy được dữ liệu lúc này, thử lại sau.") from e  # không đưa chi tiết lỗi database cho agent
    finally:
        try:
            with db.writer() as conn:
                conn.execute("INSERT INTO tool_calls (tool, args, ok, ms, rows, error) VALUES (%s,%s,%s,%s,%s,%s)",
                             (tool, Jsonb(args), error is None, (time.perf_counter() - t0) * 1000, rows, error))
        except Exception:
            log.warning("Không ghi được nhật ký tool %s", tool)


@mcp.tool(annotations=READ_ONLY)
def search_policy(query: Annotated[str, Field(min_length=2, max_length=300, description="Câu hỏi của khách hoặc nhân viên")],
                  limit: Annotated[int, Field(ge=1, le=5)] = 3) -> dict:
    """Tìm trong quy định của shop: đổi trả, bảo hành, giao hàng, thành viên, thanh toán, chăm sóc sản phẩm, quy định cửa hàng."""
    hits = _logged("search_policy", {"query": query, "limit": limit}, lambda c: search(c, query, limit))
    return {"found": bool(hits), "results": hits}


@mcp.tool(annotations=READ_ONLY)
def get_stock(product: Annotated[str, Field(min_length=2, max_length=100, description="Mã SKU hoặc vài từ trong tên, ví dụ 'túi tote'")],
              store: Annotated[str | None, Field(max_length=50, description="Tên cửa hàng hoặc thành phố")] = None) -> dict:
    """Xem số lượng tồn của sản phẩm ở từng cửa hàng."""
    rows = _logged("get_stock", {"product": product, "store": store}, lambda c: queries.stock(c, product, store))
    return {"found": bool(rows), "stock": rows}


@mcp.tool(annotations=READ_ONLY)
def sales_summary(date_from: date, date_to: date, group_by: queries.GroupBy = "store") -> dict:
    """Doanh thu (đồng) trong khoảng ngày, gồm cả hai đầu. Không tính đơn bị trả hoặc hủy. Dữ liệu mẫu có từ 01/10/2026 đến 31/12/2026."""
    def run(conn):
        if date_from > date_to:
            raise ToolError("date_from phải trước hoặc bằng date_to.")
        return queries.sales(conn, date_from, date_to, group_by)
    rows = _logged("sales_summary", {"date_from": str(date_from), "date_to": str(date_to), "group_by": group_by}, run)
    return {"rows": rows, "total_revenue": sum(r["revenue"] for r in rows)}


if __name__ == "__main__":
    mcp.run(show_banner=False)
