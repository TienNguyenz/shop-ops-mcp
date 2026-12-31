"""Tìm đoạn chính sách: theo từ khoá (full-text), theo vector (pgvector), hoặc gộp hai danh sách bằng RRF."""
from typing import Literal

from pgvector import Vector

from .text import embed, tokens

Mode = Literal["keyword", "vector", "hybrid"]
RRF_K = 60
# Dưới mức này coi như tài liệu không nói tới. Chọn trên tập dev trong eval/, không chọn trên tập test.
MIN_SIMILARITY = 0.16


def _keyword(conn, query: str, n: int) -> list[str]:
    ts = tokens(query)
    if not ts:
        return []
    rows = conn.execute(
        "SELECT id FROM doc_chunks, to_tsquery('simple', %s) q WHERE tsv @@ q ORDER BY ts_rank_cd(tsv, q, 1) DESC, id LIMIT %s",
        (" | ".join(ts), n)).fetchall()
    return [r["id"] for r in rows]


def _vector(conn, query: str, n: int) -> list[tuple[str, float]]:
    v = embed(query)
    if not any(v):
        return []
    rows = conn.execute("SELECT id, 1 - (embedding <=> %s) AS sim FROM doc_chunks ORDER BY embedding <=> %s, id LIMIT %s",
                        (Vector(v), Vector(v), n)).fetchall()
    return [(r["id"], float(r["sim"])) for r in rows]


def search(conn, query: str, k: int = 3, mode: Mode = "hybrid", min_similarity: float = MIN_SIMILARITY) -> list[dict]:
    vec = _vector(conn, query, 20)
    if not vec or vec[0][1] < min_similarity:
        return []
    ranked = {"keyword": lambda: [_keyword(conn, query, 20)], "vector": lambda: [[i for i, _ in vec]],
              "hybrid": lambda: [_keyword(conn, query, 20), [i for i, _ in vec]]}[mode]()
    score: dict[str, float] = {}
    for ids in ranked:
        for pos, i in enumerate(ids):
            score[i] = score.get(i, 0) + 1 / (RRF_K + pos + 1)
    top = sorted(score, key=lambda i: (-score[i], i))[:k]
    rows = {r["id"]: r for r in conn.execute("SELECT id, doc, heading, content FROM doc_chunks WHERE id = ANY(%s)", (top,))}
    return [rows[i] for i in top]
