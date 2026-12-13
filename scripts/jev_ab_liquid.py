#!/usr/bin/env python3
"""A/B jev against Liquid d1.2 on THIS repo's own states.

Compares three routes: the OpenCode free relay, TypeSafe's funded direct jev
account, and Liquid d1.2 (when LIQUID_API_KEY exists). Real states (actual files
from this repo) in the exact batched shape jev_find sends — `{"files": ...}`
with one noul per file (server.py:1206) — so the numbers are this tool's numbers,
not a benchmark's.

    python3 scripts/jev_ab_liquid.py            # all routes whose keys exist
    python3 scripts/jev_ab_liquid.py --jev-only  # free relay + TypeSafe, no Liquid

Prints tokens, cost at each model's list price, latency, per-file probabilities
and the disagreement between the routes, then a verdict line.

Prices (per 1M input tokens, output free): jev-1.13-free $0, TypeSafe
jev-1.13.0 $0.042, d1.2 $0.02. Token counts come from each API's own `usage`,
so no tokenizer estimate is involved.
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PRICE = {
    "jev-1.13-free": 0.0,
    "jev-1.13": 0.042,
    "jev-1.13.0": 0.042,
    "d1.2": 0.02,
    "d1.2-ultra": 0.042,
}
ZEN = "https://opencode.ai/zen/v1/systemone"
TYPESAFE = "https://api.typesafe.ai/v1/systemone"
LIQUID = "https://api.liquid.ai/decisions/v1/systemone"
ZEN_HEADERS = {
    "User-Agent": "opencode/1.18.31",
    "x-opencode-client": "desktop",
    "x-opencode-project": "global",
    "Content-Type": "application/json",
    "Accept": "application/json",
    "HTTP-Referer": "https://hermes-agent.nousresearch.com",
    "X-Title": "Hermes Agent",
}
DIRECT_HEADERS = {"Content-Type": "application/json", "Accept": "application/json"}

CRITERIA = {
    "true": "`file.content` defines, configures, or explains something the query asks about",
    "false": "`file.content` mentions the query's terms only incidentally, or is unrelated boilerplate",
}
QUERIES = [
    "where is the free-tier fallback model chosen when the relay returns 429",
    "how is the analytics ledger path published for the report script",
    "how does jev_screen detect prompt injection in fetched content",
    "where are the OpenCode relay headers and auth fingerprint defined",
    "how does jev_find rank candidate files and limit its model-call budget",
    "how is the TypeSafe direct provider selected automatically",
]
BATCH_CHARS = 40000


def candidates(query: str, limit: int = 8) -> list[Path]:
    """Real files from this repo, ranked by how many query terms they contain."""
    terms = [t for t in re.findall(r"[a-z_]{4,}", query.lower())]
    scored = []
    for path in ROOT.rglob("*"):
        if not path.is_file() or ".git" in path.parts or "__pycache__" in path.parts:
            continue
        if path.suffix not in (".py", ".md", ".json", ".yaml", ".yml", ".toml"):
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        lowered = text.lower()
        score = sum(lowered.count(t) for t in terms)
        if score:
            scored.append((score, path, text))
    scored.sort(key=lambda item: -item[0])
    return scored[:limit]


def batch(paths, query: str) -> tuple[dict, dict]:
    state = {"files": {}}
    questions = {}
    used = 0
    for i, (_score, path, text) in enumerate(paths, 1):
        if used + len(text) > BATCH_CHARS:
            continue
        used += len(text)
        state["files"][f"f{i}"] = {
            "path": str(path.relative_to(ROOT)),
            "content": text,
        }
        questions[f"f{i}"] = {
            "type": "noul",
            "instructions": (
                f"Would a developer answering {query!r} need to read "
                f"`files.f{i}.content`?"
            ),
            "criteria": CRITERIA,
        }
    return state, questions


def post(endpoint, model, key, state, questions) -> dict:
    headers = dict(ZEN_HEADERS if "opencode" in endpoint else DIRECT_HEADERS)
    headers["Authorization"] = f"Bearer {key}"
    body = {"model": model, "state": state, "questions": questions}
    req = urllib.request.Request(
        endpoint, data=json.dumps(body).encode(), method="POST", headers=headers
    )
    started = time.time()
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            payload = json.loads(resp.read())
    except urllib.error.HTTPError as e:
        return {"error": f"HTTP {e.code}: {e.read()[:200].decode('utf-8', 'replace')}"}
    payload["_ms"] = round((time.time() - started) * 1000)
    return payload


def run(label, endpoint, model, key, batches) -> dict | None:
    rows = []
    for state, qs, paths in batches:
        out = post(endpoint, model, key, state, qs)
        if "error" in out:
            print(f"{label}: {out['error']}")
            return None
        answers = out.get("answers") or {}
        usage = out.get("usage") or {}
        probs = {f: (answers.get(f) or {}).get("noul") for f in qs}
        rows.append({
            "probs": probs,
            "paths": [item["path"] for item in state["files"].values()],
            "in": usage.get("input_tokens"),
            "out": usage.get("output_tokens"),
            "ms": out["_ms"],
        })
    tokens_in = sum(r["in"] or 0 for r in rows)
    tokens_out = sum(r["out"] or 0 for r in rows)
    cost = tokens_in / 1e6 * PRICE.get(model, 0.0)
    print(
        f"{label:<12} model={model:<14} in={tokens_in:>7} out={tokens_out:>5} "
        f"cost=${cost:.6f} ms={sum(r['ms'] for r in rows):>5}"
    )
    return {"rows": rows, "in": tokens_in, "cost": cost, "ms": sum(r["ms"] for r in rows)}


def zen_key() -> str | None:
    for name in ("OPENCODE_ZEN_API_KEY", "OPENCODE_API_KEY", "JEV_API_KEY"):
        if os.environ.get(name):
            return os.environ[name]
    return None


def liquid_key() -> str | None:
    return os.environ.get("LIQUID_API_KEY") or None


def typesafe_key() -> str | None:
    return os.environ.get("TYPESAFE_API_KEY") or None


def main() -> int:
    batches = []
    for query in QUERIES:
        paths = candidates(query)
        state, qs = batch(paths, query)
        batches.append((state, qs, paths))

    key = zen_key()
    if not key:
        print("no OpenCode key in env (the free relay needs one to identify the caller)")
        return 2
    jev = run("free relay", ZEN, "jev-1.13-free", key, batches)

    ts_key = typesafe_key()
    if ts_key:
        paid = run("typesafe", TYPESAFE, "jev-1.13.0", ts_key, batches)
    else:
        paid = None
        print("typesafe paid jev: SKIPPED (no TYPESAFE_API_KEY)")

    if "--jev-only" in sys.argv or not liquid_key():
        if jev and paid:
            print("\nliquid d1.2: SKIPPED (set LIQUID_API_KEY once in ~/.hermes/.env)")
        return 0
    d12 = run("liquid", LIQUID, "d1.2", liquid_key(), batches)
    if not (jev and d12):
        return 1

    diffs = []
    crossings = 0
    top1_matches = 0
    for i, query in enumerate(QUERIES):
        jrow = jev["rows"][i]
        drow = d12["rows"][i]
        print(f"\n{query}")
        print("  file | free | typesafe | liquid | Δ")
        for f, path in zip(jrow["probs"], jrow["paths"]):
            jp = jrow["probs"].get(f)
            dp = drow["probs"].get(f)
            tp = paid["rows"][i]["probs"].get(f) if paid else None
            if jp is None or dp is None:
                continue
            delta = abs(float(jp) - float(dp))
            diffs.append(delta)
            crossed = (float(jp) >= 0.5) != (float(dp) >= 0.5)
            crossings += int(crossed)
            ts = f"{float(tp):.3f}" if tp is not None else "-"
            flag = "  <-- 0.5 crossing" if crossed else ""
            print(f"  {path} | {float(jp):.3f} | {ts} | {float(dp):.3f} | {delta:.3f}{flag}")

        jpairs = [(f, float(p)) for f, p in jrow["probs"].items() if p is not None]
        dpairs = [(f, float(p)) for f, p in drow["probs"].items() if p is not None]
        if jpairs and dpairs:
            jf = max(jpairs, key=lambda item: item[1])[0]
            df = max(dpairs, key=lambda item: item[1])[0]
            top1_matches += int(jf == df)

    if diffs:
        print(f"\nmean |Δprob| free-vs-d1.2 over {len(diffs)} decisions: "
              f"{sum(diffs) / len(diffs):.3f}")
        print(f"0.5 threshold crossings: {crossings}/{len(diffs)}")
        print(f"top-1 agreement: {top1_matches}/{len(QUERIES)} queries")
    if paid and paid["cost"]:
        print(f"cost ratio d1.2/paid-jev: {d12['cost'] / paid['cost']:.2f}x")
    return 0


if __name__ == "__main__":
    sys.exit(main())
