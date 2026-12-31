"""Hỏi Claude thật (qua Claude Code) rồi chấm. Chạy: uv run python eval/run_agent.py [dev|test] [model]

- câu có đáp án: agent phải trả lời và dẫn đúng id nguồn
- câu ngoài tài liệu: agent phải nói không có thông tin
Tốn tiền gọi model, nên chỉ chạy khi đổi cách tìm hoặc đổi lời dặn agent.
"""
import json
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = {"type": "object", "additionalProperties": False, "required": ["co_thong_tin", "tra_loi", "nguon"],
          "properties": {"co_thong_tin": {"type": "boolean", "description": "Tài liệu có nói thẳng tới điều được hỏi không"},
                         "tra_loi": {"type": "string"}, "nguon": {"type": "array", "items": {"type": "string"}, "description": "id đoạn đã dùng"}}}


def ask(q: str, model: str) -> dict:
    cmd = [shutil.which("claude"), "-p", "--model", model, "--output-format", "json", "--json-schema", json.dumps(SCHEMA),
           "--mcp-config", str(ROOT / ".mcp.json"), "--strict-mcp-config", "--allowedTools", "mcp__shop-ops__search_policy",
           "--tools", "", "--setting-sources", "project", "--no-session-persistence", "--max-budget-usd", "0.15"]
    p = subprocess.run(cmd, input=q, capture_output=True, text=True, encoding="utf-8", cwd=ROOT, timeout=120)
    try:
        out = json.loads(p.stdout)
        return {**out["structured_output"], "cost": out.get("total_cost_usd", 0)}
    except (ValueError, KeyError, TypeError):
        return {"error": (p.stdout + p.stderr)[-300:], "cost": 0}


def main(split: str, model: str) -> None:
    data = json.loads((ROOT / "eval" / "questions.json").read_text(encoding="utf-8"))[split]
    with ThreadPoolExecutor(4) as pool:
        got = list(pool.map(lambda c: ask(c["q"], model), data))
    good = {True: 0, False: 0}
    for c, r in zip(data, got):
        inside = bool(c["ids"])
        ok = "error" not in r and r["co_thong_tin"] == inside and (not inside or c["ids"][0] in r["nguon"])
        good[inside] += ok
        if not ok:
            print("SAI:", c["q"], "| cần", c["ids"], "|", json.dumps(r, ensure_ascii=False))
    n = sum(bool(c["ids"]) for c in data)
    print(f"{model}, tập {split}: trả lời đúng nguồn {good[True]}/{n}, nói không có thông tin {good[False]}/{len(data) - n}, "
          f"lỗi gọi {sum('error' in r for r in got)}, ${sum(r['cost'] for r in got):.2f}")


if __name__ == "__main__":
    a = sys.argv[1:]
    main(a[0] if a else "test", a[1] if len(a) > 1 else "sonnet")
