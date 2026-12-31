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
uv run python -m shop_ops.seed   # lần đầu tải model embedding 0,22 GB
uv run pytest
```

Mở Claude Code trong thư mục này, nó sẽ đọc `.mcp.json` và hỏi có cho dùng `shop-ops` không. Thử hỏi: "Túi tote ở Đà Nẵng còn mấy cái?"

Muốn chạy qua HTTP: `uv run uvicorn shop_ops.api:app --host 127.0.0.1 --port 8010`. MCP nằm ở `/mcp`, số liệu gọi tool ở `/stats`. Bản này chưa có đăng nhập nên chỉ mở trên máy.

## Cách tìm quy định

- **Từ khóa**: full-text của PostgreSQL trên chữ đã bỏ dấu.
- **Theo nghĩa**: vector từ model `paraphrase-multilingual-MiniLM-L12-v2`, chạy trên máy bằng [fastembed](https://github.com/qdrant/fastembed), lưu trong pgvector.
- Câu có dấu thì gộp hai danh sách bằng RRF. Câu gõ không dấu chỉ dùng từ khóa, vì model gần như không hiểu tiếng Việt không dấu (trên tập dev: đúng 2/9 câu, từ khóa đúng 8/9).

## Đúng tới đâu

Đo ngày 31/12/2026 trên 24 câu test, không dùng để chỉnh thông số: 18 câu có đáp án, 6 câu tài liệu không nói tới.

**Bước tìm** (`uv run --group eval python eval/run_eval.py test`)

| Cách tìm | Đoạn đúng nằm trong 3 đoạn đầu | Đứng đầu |
|---|---|---|
| Bản đầu: gộp từ khóa với vector băm chữ | 11/18 | 7/18 |
| Chỉ từ khóa | 16/18 | 11/18 |
| Chỉ vector | 13/18 | 7/18 |
| Gộp (đang dùng) | 16/18 | 13/18 |

Bản đầu thấp một phần vì ngưỡng điểm chặn nhầm câu có đáp án. So với chỉ dùng từ khóa, model embedding giúp đưa đoạn đúng lên đầu nhiều hơn chứ không tìm thêm được câu nào trên tập test.

**Cả agent** (`uv run python eval/run_agent.py test sonnet`, tốn khoảng 0,3 USD)

| | Claude Sonnet |
|---|---|
| Trả lời và dẫn đúng nguồn | 17/18 |
| Nói không có thông tin khi tài liệu không nói tới | 6/6 |

Câu ngoài tài liệu vẫn có điểm tương đồng tới 0,66, cao hơn nhiều câu có đáp án, nên không đặt được ngưỡng nào để bước tìm tự từ chối. Việc đó giao cho agent: lời dặn trong server nói rõ đoạn trả về chỉ là gần nghĩa nhất, phải đọc xem có trả lời đúng câu hỏi không.

## Còn thiếu

- Bộ câu hỏi nhỏ, do AI soạn cùng tài liệu mẫu, chưa phải câu hỏi thật của khách. Phần agent mới chạy một lượt.
- Bước tìm còn sót, ví dụ "mua bao nhiêu thì được freeship" không ra đoạn phí giao hàng nếu agent không hỏi lại bằng cách khác.
- Chưa có đăng nhập và phân quyền theo nhân viên.

Dự án làm cùng Claude Code.
