"""Tìm đoạn chính sách: theo từ khoá (full-text), theo vector (pgvector), hoặc gộp hai danh sách bằng RRF."""
from typing import Literal

from pgvector import Vector

from .text import embed, tokens

Mode = Literal["keyword", "vector", "hybrid"]
# Hai số dưới chọn trên tập dev trong eval/, không chọn trên tập test.
RRF_K = 5  # từ 2 đến 10 cho kết quả như nhau; 60 (mức hay dùng) thì quá phẳng với 27 đoạn, đoạn nhiễu dễ chen lên
# Chỉ chặn câu lạc đề hẳn. Câu ngoài tài liệu có điểm tới 0,66, cao hơn nhiều câu có đáp án, nên không ngưỡng nào tách được
# hai nhóm; agent phải tự đọc đoạn văn xem có trả lời đúng câu hỏi không.
MIN_SIMILARITY = 0.25


def _keyword(conn, query: str, n: int) -> list[str]:
    ts = tokens(query)
    if not ts:
        return []
    rows = conn.execute(
        "SELECT id FROM doc_chunks, to_tsquery('simple', %s) q WHERE tsv @@ q ORDER BY ts_rank_cd(tsv, q, 1) DESC, id LIMIT %s",
        (" | ".join(ts), n)).fetchall()
    return [r["id"] for r in rows]


def _vector(conn, query: str, n: int) -> list[tuple[str, float]]:
    if not tokens(query):  # chỉ có ký hiệu hoặc từ đệm
        return []
    v = Vector(embed([query])[0])
    rows = conn.execute("SELECT id, 1 - (embedding <=> %s) AS sim FROM doc_chunks ORDER BY embedding <=> %s, id LIMIT %s",
                        (v, v, n)).fetchall()
    return [(r["id"], float(r["sim"])) for r in rows]


def search(conn, query: str, k: int = 3, mode: Mode = "hybrid", min_similarity: float = MIN_SIMILARITY) -> list[dict]:
    if mode == "hybrid" and query.isascii():
        mode = "keyword"  # gõ không dấu: model gần như không hiểu, còn tìm từ khoá đã bỏ dấu sẵn cả hai bên
    ranked = []
    if mode != "keyword":
        vec = _vector(conn, query, 20)
        if not vec or vec[0][1] < min_similarity:
            return []
        ranked.append([i for i, _ in vec])
    if mode != "vector":
        ranked.append(_keyword(conn, query, 20))
    score: dict[str, float] = {}
    for ids in ranked:
        for pos, i in enumerate(ids):
            score[i] = score.get(i, 0) + 1 / (RRF_K + pos + 1)
    top = sorted(score, key=lambda i: (-score[i], i))[:k]
    rows = {r["id"]: r for r in conn.execute("SELECT id, doc, heading, content FROM doc_chunks WHERE id = ANY(%s)", (top,))}
    return [rows[i] for i in top]
