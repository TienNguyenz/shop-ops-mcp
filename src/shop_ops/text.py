"""Chuẩn hoá tiếng Việt và tạo vector.

Vector ở đây là bản mốc: băm từ, cặp từ và cụm 3-4 ký tự vào 1024 ô (hashing trick). Nó chạy ngay trên máy, không cần
tải model hay khoá API, nhưng chỉ bắt được chữ giống nhau, KHÔNG hiểu từ đồng nghĩa. Muốn thay bằng model embedding
thì viết hàm khác trả về 1024 số và đổi `embed`.
"""
import math
import re
import unicodedata
import zlib

DIM = 1024
# Từ xuất hiện trong gần như câu hỏi nào, không giúp phân biệt đoạn văn
STOP = set("a anh ban bao bi cac cai chi cho co cua da de di duoc em gi hang hay khach khong la lam len mot muon nao nay neu nhe "
           "nhieu nhung o ra roi sao se shop thi tren tui toi va vay ve voi xin".split())


def normalize(s: str) -> str:
    s = unicodedata.normalize("NFD", s.lower().replace("đ", "d"))
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def tokens(s: str) -> list[str]:
    return [t for t in normalize(s).split() if t not in STOP]


def embed(s: str) -> list[float]:
    ts = tokens(s)
    feats = [("w:" + t, 1.0) for t in ts]
    feats += [("b:" + a + "_" + b, 1.5) for a, b in zip(ts, ts[1:])]
    for t in ts:
        p = f"<{t}>"
        feats += [("c:" + p[i:i + n], 0.3) for n in (3, 4) for i in range(len(p) - n + 1)]
    v = [0.0] * DIM
    for name, weight in feats:
        h = zlib.crc32(name.encode())
        v[h % DIM] += weight if h & 0x80000000 else -weight
    size = math.sqrt(sum(x * x for x in v))
    return [x / size for x in v] if size else v
