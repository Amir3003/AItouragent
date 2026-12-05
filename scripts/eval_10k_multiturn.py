"""Round 3 evaluator: runs ALL multi-turn dialogues of tests/data/synthetic_10k_multiturn.jsonl (or any --data file) through the REAL
pipeline.handle with the session state kept between the 4–8 turns of one dialogue, and checks EVERY turn:

  * no invented month, no broken text, the reply language                       (train_eval_1000.check_turn)
  * a counter-question (visa / baggage / layover / meals / BETA / …) is ANSWERED first, never answered with the questionnaire or the
    popular-destinations stub, and the already collected slots do not move
  * the accumulated slots are exactly what the guest said (no sticking of an old country / party / children / budget / nights)
  * on the turn that completes the request the hotel cards are shown, and EVERY card matches the final country, nights and party
    (and the old country never leaks into the reply or the cards); cards respect the budget unless the bot said it relaxed it

The output is short on purpose: a summary per scenario and per ROOT CAUSE with 2 examples each (the first failing turn of a dialogue
is its root cause; the turns after it are not counted).

    python scripts/eval_10k_multiturn.py                         # all 10 000 dialogues, all CPU cores
    python scripts/eval_10k_multiturn.py --scenario 03 --limit 300
    python scripts/eval_10k_multiturn.py --data /tmp/fresh.jsonl # an independent fresh seed
    python scripts/eval_10k_multiturn.py --cause "slot:adults" --show 10     # full detail of one cause
    python scripts/eval_10k_multiturn.py --out fails.jsonl
"""

from __future__ import annotations

import argparse
import asyncio
import json
import multiprocessing as mp
import os
import re
import sys
import tempfile
import time
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "tests" / "data" / "synthetic_10k_multiturn.jsonl"
TODAY = date(2026, 12, 5)
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import train_eval_1000 as te  # noqa: E402  (check_turn, make_pipeline, country_names, norm)
from agents import textnorm  # noqa: E402  (a typo'd month the guest DID name must not count as «invented»)


def load(path: Path = DATA) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def check_cards(a: dict, resp, reply_norm: str) -> list[str]:
    """`match`: every hotel card is for the final country / nights / party; the dropped country never leaks; cards respect the budget."""
    out: list[str] = []
    m = a.get("match")
    if m and resp.results:
        for c in resp.results:
            if c.country != m["country"]:
                out.append(f"card country {c.country!r}, expected {m['country']!r}")
                break
        for field in ("nights", "adults", "children"):
            bad = {getattr(c, field) for c in resp.results if getattr(c, field) != m[field]}
            if bad:
                out.append(f"card {field} {sorted(bad)}, expected {m[field]}")
        if "ages" in m:
            bad = {tuple(c.children_ages) for c in resp.results if list(c.children_ages) != m["ages"]}
            if bad:
                out.append(f"card children_ages {sorted(bad)}, expected {m['ages']}")
    body = re.sub(r"(?:без|not|қарастырылмайды|excluding)\s*:[^\n.]*", " ", reply_norm)      # «без: Греция» is the bot REMEMBERING the dropped country, not a leak
    for name in (m or {}).get("not_in_reply", []):
        if te.norm(name) in body:
            out.append(f"dropped country leaks into the reply: {name!r}")
    s = resp.slots
    if resp.results and getattr(s, "budget_kzt", None) and not resp.meta.relaxed:
        over = [c.total_price_kzt for c in resp.results if c.total_price_kzt > s.budget_kzt]
        if over:
            out.append(f"{len(over)} card(s) over the budget {s.budget_kzt} without a relaxed note")
    return out


def cause_of(kind: str, problem: str) -> str:
    """A short root-cause key from the turn kind and the first problem text."""
    p = problem
    if p.startswith("slot ") and "should be empty" in p:
        c = "slot_not_empty:" + p.split()[1]
    elif p.startswith("slot "):
        c = "slot:" + p.split()[1].rstrip(":")
    elif p.startswith("no hotel cards"):
        c = "no_cards_when_complete"
    elif p.startswith("hotel cards shown"):
        c = "cards_before_complete"
    elif p.startswith("first paragraph lacks") or p.startswith("reply lacks"):
        c = "answer_missing"
    elif p.startswith("forbidden text"):
        c = "forbidden:" + (re.findall(r"'([^']*)'", p) or ["?"])[0][:24]
    elif p.startswith("card ") or p.startswith("dropped") or "over the budget" in p:
        c = "cards_mismatch:" + p.split()[1] if p.startswith("card ") else "cards_mismatch:" + p.split()[0]
    elif p.startswith("exception"):
        c = "exception"
    else:
        c = p.split(":")[0][:30]
    return f"{kind}|{c}"


def run_chunk(args: tuple) -> dict:
    dialogs, = args
    from schemas import SessionState
    tmp = tempfile.mkdtemp()
    _client, pipeline = te.make_pipeline(tmp)
    loop = asyncio.new_event_loop()
    names = te.country_names()
    fails: list[dict] = []
    turns = bad_turns = 0
    for d in dialogs:
        state = SessionState()
        lang = d["lang"]
        for i, text in enumerate(d["turns"]):
            a = d["assertions"][i]
            turns += 1
            try:
                resp, state = loop.run_until_complete(pipeline.handle(state, text, lang=lang, today=TODAY))
            except Exception as exc:                                                   # a crash is a failure
                fails.append({"id": d["id"], "scenario": d["category"], "lang": lang, "turn": i, "kind": a.get("kind", "?"), "cause": cause_of(a.get("kind", "?"), "exception"),
                              "text": text, "problems": [f"exception: {exc!r}"], "reply": "", "history": d["turns"][: i + 1]})
                bad_turns += 1
                break
            probs = te.check_turn(lang, [textnorm.fix_typos(t) for t in d["turns"][: i + 1]], resp.reply, resp.slots, len(resp.results), a, names)
            probs += check_cards(a, resp, te.norm(resp.reply))
            if probs:
                kind = a.get("kind", "?")
                fails.append({"id": d["id"], "scenario": d["category"], "lang": lang, "turn": i, "kind": kind, "cause": cause_of(kind, probs[0]),
                              "text": text, "problems": probs, "reply": resp.reply, "history": d["turns"][: i + 1]})
                bad_turns += 1
                break                                   # the rest of the dialogue is a cascade of this root cause
    return {"fails": fails, "turns": turns, "bad": bad_turns, "dialogs": len(dialogs)}


def evaluate(dialogs: list[dict], jobs: int | None = None) -> tuple[list[dict], int]:
    jobs = jobs or max(1, (os.cpu_count() or 2))
    if jobs == 1 or len(dialogs) < 40:
        parts = [run_chunk((dialogs,))]
    else:
        size = max(20, len(dialogs) // (jobs * 4))
        chunks = [(dialogs[i:i + size],) for i in range(0, len(dialogs), size)]
        with mp.get_context("fork").Pool(jobs) as pool:
            parts = pool.map(run_chunk, chunks, chunksize=1)
    fails = [f for p in parts for f in p["fails"]]
    turns = sum(p["turns"] for p in parts)
    return fails, turns


def short(s: str, n: int = 150) -> str:
    return s.replace("\n", " | ")[:n]


def report(dialogs: list[dict], fails: list[dict], turns: int, secs: float, examples: int = 2, show_cause: str | None = None, show: int = 0) -> None:
    n = len(dialogs)
    failed = len({f["id"] for f in fails})
    print(f"\n{n - failed}/{n} dialogues passed ({100 * (n - failed) / max(n, 1):.2f} %), {turns} turns, {secs:.0f}s")
    per_sc: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for d in dialogs:
        per_sc[d["category"]][0] += 1
    for f in fails:
        per_sc[f["scenario"]][1] += 1
    per_lang = Counter(d["lang"] for d in dialogs)
    bad_lang = Counter(f["lang"] for f in fails)
    print("\nscenario                     total  failed   pass %")
    for k in sorted(per_sc):
        t, b = per_sc[k]
        print(f"  {k:<26} {t:>6} {b:>7} {100 * (t - b) / t:>8.1f}")
    print("  by language: " + ", ".join(f"{l} {per_lang[l] - bad_lang[l]}/{per_lang[l]}" for l in ("ru", "kk", "en")))
    if not fails:
        return
    groups: dict[str, list[dict]] = defaultdict(list)
    for f in fails:
        groups[f["cause"]].append(f)
    print(f"\nroot causes ({len(groups)}):  count  cause")
    for cause, items in sorted(groups.items(), key=lambda kv: -len(kv[1])):
        langs = Counter(i["lang"] for i in items)
        print(f"  {len(items):>5}  {cause}   [{', '.join(f'{k}:{v}' for k, v in langs.items())}]")
        if show_cause and cause != show_cause:
            continue
        for ex in items[: (show or examples) if show_cause else examples]:
            print(f"        - {ex['id']} {ex['lang']} t{ex['turn']}: «{short(ex['text'], 90)}»  ✗ {short('; '.join(ex['problems']), 140)}")
            print(f"          reply: {short(ex['reply'], 170)}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(DATA))
    ap.add_argument("--scenario", help="prefix of the scenario name, e.g. 03")
    ap.add_argument("--lang", choices=["ru", "kk", "en"])
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--jobs", type=int, default=0)
    ap.add_argument("--examples", type=int, default=2)
    ap.add_argument("--cause", help="show N examples for this exact cause key only")
    ap.add_argument("--show", type=int, default=0)
    ap.add_argument("--out", help="write the failures as JSON lines")
    args = ap.parse_args()
    dialogs = load(Path(args.data))
    if args.scenario:
        dialogs = [d for d in dialogs if d["category"].startswith(args.scenario)]
    if args.lang:
        dialogs = [d for d in dialogs if d["lang"] == args.lang]
    if args.limit:
        step = max(1, len(dialogs) // args.limit)
        dialogs = dialogs[::step][: args.limit]
    t0 = time.time()
    fails, turns = evaluate(dialogs, args.jobs or None)
    report(dialogs, fails, turns, time.time() - t0, args.examples, args.cause, args.show)
    if args.out:
        Path(args.out).write_text("\n".join(json.dumps(f, ensure_ascii=False) for f in fails) + "\n", encoding="utf-8")
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
