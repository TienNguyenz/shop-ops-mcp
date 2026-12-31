# shop-ops-mcp

MCP Server cho nhân viên một shop thời trang. Hỏi bằng tiếng Việt trong Claude Code, agent tự tra quy định, tồn kho và doanh số.

Toàn bộ dữ liệu là giả: 7 tài liệu quy định, 10 sản phẩm, 4 cửa hàng, đơn hàng quý 4/2026.

## Agent gọi được gì

| Tool | Việc |
|---|---|
| `search_policy` | Tìm trong quy định, trả về đoạn văn kèm id nguồn. Không thấy thì trả `found: false` |
| `get_stock` | Tồn kho theo tên hoặc mã sản phẩm, lọc theo cửa hàng hay thành phố |
| `sales_summary` | Doanh thu theo cửa hàng, sản phẩm, loại hàng hoặc tháng |

Agent không gửi SQL. Tool chạy bằng một tài khoản PostgreSQL chỉ có quyền đọc, và mỗi lượt gọi được ghi vào bảng `tool_calls` (tham số, thời gian, lỗi).

## Chạy thử

Cần Docker và [uv](https://docs.astral.sh/uv/).

```
docker compose up -d --wait
uv sync
uv run python -m shop_ops.seed
uv run pytest
```

Mở Claude Code trong thư mục này, nó sẽ đọc `.mcp.json` và hỏi có cho dùng `shop-ops` không. Thử hỏi: "Túi tote ở Đà Nẵng còn mấy cái?"

Muốn chạy qua HTTP: `uv run uvicorn shop_ops.api:app --host 127.0.0.1 --port 8010`. MCP nằm ở `/mcp`, số liệu gọi tool ở `/stats`. Bản này chưa có đăng nhập nên chỉ mở trên máy.

## Tìm kiếm đúng tới đâu

`uv run --group eval python eval/run_eval.py test`, đo ngày 31/12/2026 trên 24 câu không dùng để chỉnh thông số:

| Cách tìm | Đoạn đúng nằm trong 3 đoạn đầu | Đứng đầu | Từ chối đúng câu ngoài tài liệu |
|---|---|---|---|
| Từ khóa (full-text) | 12/18 | 7/18 | 5/6 |
| Vector băm chữ (pgvector) | 11/18 | 8/18 | 5/6 |
| Gộp hai cách (đang dùng) | 11/18 | 7/18 | 5/6 |

Kết quả còn thấp. Vector hiện tại chỉ so mặt chữ nên không biết "freeship" là "miễn phí vận chuyển", và gộp hai cách cũng chưa tốt hơn dùng riêng từ khóa. Bước tiếp theo là thay bằng model embedding rồi đo lại trên cùng bộ câu hỏi.

Câu hỏi và đáp án do AI soạn cùng tài liệu mẫu, chưa phải câu hỏi thật của khách.
