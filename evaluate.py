"""Run a paired experiment or audit saved model output without Ollama."""
import argparse
from collections import Counter
import json
from pathlib import Path
import platform
import re
import statistics

import model
from qa import ask, validate
from reader import ROOT, Paper, PAPERS, clean

MODES = ("head", "rag")


def read(path):
    return [json.loads(line) for line in path.read_text(encoding="utf8").splitlines() if line.strip()]


def encode(data):
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"))


def grade(case, trace, hits):
    result = validate(trace, hits, case["question"])
    answer = re.sub(r"[\s,，]", "", clean(result["answer"]).casefold().replace("−", "-"))
    found = any(h["page"] in case["pages"] for h in hits)
    cited = result["page"] in case["pages"]
    match = bool(case["pages"] and re.search(case["pattern"].replace(" ", ""), answer))
    ok = cited and match if case["pages"] else result["page"] is None
    return dict(id=case["id"], group=case["group"], mode=trace["mode"],
                retrieved=found, cited=cited, keyword=match, ok=ok, **result)


def summary(scored, logs):
    result = {}
    for mode in MODES:
        rows = [r for r in scored if r["mode"] == mode]
        positive = [r for r in rows if r["group"] != "无依据"]
        neg = [r for r in rows if r["group"] == "无依据"]
        traces = [t for t in logs if t["mode"] == mode]
        result[mode] = {
            "total": len(rows), "positive": len(positive), "negative": len(neg),
            "retrieved": sum(r["retrieved"] for r in positive),
            "cited": sum(r["cited"] for r in positive),
            "supported_keyword": sum(r["ok"] for r in positive),
            "unsupported_answers": sum(not r["ok"] for r in neg),
            "success": sum(r["ok"] for r in rows),
            "positive_refusals": sum(r["page"] is None for r in positive),
            "failed": [r["id"] for r in rows if not r["ok"]],
            "input_tokens": sum(r["input_tokens"] for r in traces),
            "output_tokens": sum(r["output_tokens"] for r in traces),
            "mean_s": round(statistics.mean(t["elapsed"] for t in traces), 3),
            "reasons": dict(Counter(r["reason"] for r in rows if r["reason"])),
        }
    return result


def run(folder):
    folder.mkdir(parents=True, exist_ok=False)
    meta = model.info()
    if not meta:
        raise RuntimeError("需要先运行 ollama pull qwen3:4b")
    meta_out = {"digest": meta["digest"], "model": model.MODEL, "python": platform.python_version(),
                "ollama": model.request("version"), "options": model.OPTIONS, "think": False}
    (folder/"config.json").write_text(encode(meta_out), encoding="utf8")
    with (folder/"log.jsonl").open("w", encoding="utf8") as out:
        # Alternate the order to limit systematic warm-up bias.
        for i, case in enumerate(cases):
            for mode in MODES[::1 if i % 2 == 0 else -1]:
                trace = ask(papers[case["paper"]], case["question"], mode)
                trace["id"], trace["mode"] = case["id"], mode
                trace["pages"] = [h["page"] for h in trace.pop("hits")]
                out.write(encode(trace)+"\n")
                out.flush()
                print(case["id"], mode, trace["page"], trace["answer"], trace["elapsed"], flush=True)


def audit(folder, write=False):
    logs = read(folder/"log.jsonl")
    index = {x["id"]: x for x in cases}
    expected = Counter((x, m) for x in index for m in MODES)
    assert len(cases) == len(index) and expected == Counter((r["id"], r["mode"]) for r in logs)
    scored = []
    for t in logs:
        case = index[t["id"]]
        hits = papers[case["paper"]].search(case["question"], t["mode"])
        assert [h["page"] for h in hits] == t["pages"], t["id"]
        row = grade(case, t, hits)
        assert all(row[k] == t[k] for k in ("answer", "page", "quote")), t["id"]
        scored.append(row)
    data = summary(scored, logs)
    path = folder/"summary.json"
    if write:
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2)+"\n", encoding="utf8")
        (folder/"scores.jsonl").write_text("".join(encode(s)+"\n" for s in scored), encoding="utf8")
    else:
        assert data == json.loads(path.read_text(encoding="utf8"))
        assert scored == read(folder/"scores.jsonl")
    print(json.dumps(data, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", type=Path, help="Fresh output directory. Omit to verify the saved experiment.")
    args = parser.parse_args()
    cases = read(ROOT/"cases.jsonl")
    papers = {key: Paper(path.read_bytes()) for key, path in PAPERS.items()}
    if args.run:
        run(args.run)
    audit(args.run or ROOT/"results", bool(args.run))
