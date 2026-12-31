"""Chuẩn hoá tiếng Việt và tạo vector.

Vector do model paraphrase-multilingual-MiniLM-L12-v2 (0,22 GB) tạo ngay trên máy qua fastembed, không cần khoá API.
Model tải về `.models/` ở lần chạy đầu. Đổi model thì đổi cả DIM, cột vector trong schema.sql và chọn lại MIN_SIMILARITY.
"""
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

from fastembed import TextEmbedding

MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
DIM = 384
MODEL_DIR = Path(__file__).resolve().parents[2] / ".models"
# Từ xuất hiện trong gần như câu hỏi nào, không giúp phân biệt đoạn văn
STOP = set("a anh ban bao bi cac cai chi cho co cua da de di duoc em gi hang hay khach khong la lam len mot muon nao nay neu nhe "
           "nhieu nhung o ra roi sao se shop thi tren tui toi va vay ve voi xin".split())


def normalize(s: str) -> str:
    s = unicodedata.normalize("NFD", s.lower().replace("đ", "d"))
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def tokens(s: str) -> list[str]:
    return [t for t in normalize(s).split() if t not in STOP]


@lru_cache(maxsize=1)
def _model() -> TextEmbedding:
    return TextEmbedding(MODEL, cache_dir=str(MODEL_DIR))


def embed(texts: list[str]) -> list[list[float]]:
    return [v.tolist() for v in _model().embed(texts)]
