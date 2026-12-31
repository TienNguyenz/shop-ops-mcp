"""So các model embedding trên tập DEV, không cần database. Chạy: uv run python eval/compare_models.py <tên model>"""
import json
import sys
import time
from pathlib import Path

import numpy as np
from fastembed import TextEmbedding

from shop_ops.seed import read_chunks

name = sys.argv[1]
data = json.loads((Path(__file__).parent / "questions.json").read_text(encoding="utf-8"))["dev"]
chunks = read_chunks()
ids = [c[0] for c in chunks]
m = TextEmbedding(name)
qp, pp = ("query: ", "passage: ") if "e5" in name else ("", "")


def vecs(texts):
    v = np.array(list(m.embed(texts)))
    return v / np.linalg.norm(v, axis=1, keepdims=True)


D = vecs([f"{pp}{d}. {h}. {b}" for _, d, h, b in chunks])
t = time.perf_counter()
S = vecs([qp + c["q"] for c in data]) @ D.T
ms = (time.perf_counter() - t) * 1000 / len(data)
top3 = top1 = 0
print(name)
for c, s in zip(data, S):
    o = np.argsort(-s)
    got = [ids[i] for i in o[:3]]
    if c["ids"]:
        top3 += c["ids"][0] in got
        top1 += got[0] == c["ids"][0]
    print(f"  {'có   ' if c['ids'] else 'KHÔNG'} max={s.max():.3f} {'ok ' if c['ids'] and c['ids'][0] in got else '-  '} {c['q']} -> {got}")
print(f"  recall@3 {top3}/12  top1 {top1}/12  {ms:.0f} ms/câu")
