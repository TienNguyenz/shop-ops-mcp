"""So ba cách tìm trên bộ câu hỏi. Chạy: uv run --group eval python eval/run_eval.py [dev|test]

- recall@3: Ragas IDBasedContextRecall (đoạn đúng có nằm trong 3 đoạn đầu không)
- top1: đoạn đúng đứng đầu
- từ chối đúng: câu mà tài liệu không nói tới thì phải trả về rỗng
"""
import asyncio
import json
import sys
import warnings
from pathlib import Path

warnings.filterwarnings("ignore", category=DeprecationWarning)
from ragas import SingleTurnSample  # noqa: E402
from ragas.metrics import IDBasedContextRecall  # noqa: E402

from shop_ops.db import reader  # noqa: E402
from shop_ops.search import MIN_SIMILARITY, search  # noqa: E402


async def main(split: str) -> None:
    data = json.loads((Path(__file__).parent / "questions.json").read_text(encoding="utf-8"))[split]
    yes, no = [c for c in data if c["ids"]], [c for c in data if not c["ids"]]
    metric = IDBasedContextRecall()
    print(f"Tập {split}: {len(yes)} câu có đáp án, {len(no)} câu ngoài tài liệu, ngưỡng {MIN_SIMILARITY}")
    with reader() as conn:
        for mode in ("keyword", "vector", "hybrid"):
            recall = top1 = 0.0
            missed = []
            for c in yes:
                got = [h["id"] for h in search(conn, c["q"], 3, mode)]
                r = await metric.single_turn_ascore(SingleTurnSample(retrieved_context_ids=got, reference_context_ids=c["ids"])) if got else 0.0
                recall += r
                top1 += bool(got) and got[0] in c["ids"]
                if r < 1:
                    missed.append((c["q"], got))
            refused = sum(not search(conn, c["q"], 3, mode) for c in no)
            print(f"{mode:8} recall@3 {recall:.0f}/{len(yes)}  top1 {top1:.0f}/{len(yes)}  từ chối đúng {refused}/{len(no)}")
            if mode == "hybrid":
                for q, got in missed:
                    print("   sót:", q, "->", got)


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else "test"))
