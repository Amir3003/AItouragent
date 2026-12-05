"""Train / eval loop for the Lanvek AI dialogue rules: runs ALL dialogues of BOTH corpora through the real pipeline
(context kept between the turns of one dialogue) and checks every reply:
  * tests/data/synthetic_1000_dialogs.jsonl        — v1, 1000 clean «dictionary» dialogues (scripts/gen_dialogs_1000.py)
  * tests/data/synthetic_1000_natural_v2.jsonl     — v2, 1000 live dialogues: case forms, typos, no «?», multi-turn (scripts/gen_dialogs_v2_natural.py)

    python scripts/train_eval_1000.py                  # both corpora, per-category table, exit code 1 on any failure
    python scripts/train_eval_1000.py --corpus v2      # one corpus only (v1 | v2 | all)
    python scripts/train_eval_1000.py --show 25        # print the first 25 failing turns with the reply
    python scripts/train_eval_1000.py --category 05    # one cluster only
    python scripts/train_eval_1000.py --out fails.jsonl

Checks on EVERY turn (no per-dialogue opt-in):
  * no invented month: «в феврале» / «in February» / «ақпанда» may appear only after the guest named a month, a date or a holiday;
  * the reply is not empty / broken (None, NaN, braces, tracebacks) and is in the language of the dialogue;
  * then the per-turn assertions of the dataset (first_any, any, all, forbid, countries, cards, slots, slots_null, budget_text).
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import os
import re
import sys
import tempfile
import time
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
from typing import Any, Iterable

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "tests" / "data" / "synthetic_1000_dialogs.jsonl"
DATA_V2 = ROOT / "tests" / "data" / "synthetic_1000_natural_v2.jsonl"
CORPORA = {"v1": DATA, "v2": DATA_V2}
TODAY = date(2026, 12, 5)                       # fixed: the corpus must not depend on the day it is run

sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

# ── text helpers ─────────────────────────────────────────────────────────────
_MONTH_STEMS = (
    "январ", "феврал", "март", "апрел", "мая", "мае", "май", "июн", "июл", "август", "сентябр", "октябр", "ноябр", "декабр",
    "қаңтар", "ақпан", "наурыз", "сәуір", "мамыр", "маусым", "шілде", "тамыз", "қыркүйек", "қазан", "қараша", "желтоқсан",
    "january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december",
    "новый год", "новогод", "new year", "жаңа жыл", "майск", "бархатн", "velvet", "барқыт", "наурыз", "nauryz", "лето", "летом", "зим", "осен", "весн",
    "summer", "winter", "autumn", "spring", "жаз", "қыс", "күз", "көктем")
_DATE_RE = re.compile(r"\b\d{1,2}[./-]\d{1,2}([./-]\d{2,4})?\b|\b20\d\d-\d\d-\d\d\b")
_PREP = ("январе", "феврале", "марте", "апреле", "мае", "июне", "июле", "августе", "сентябре", "октябре", "ноябре", "декабре")
_EN = ("january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december")
_KK_IN = ("қаңтарда", "ақпанда", "наурызда", "сәуірде", "мамырда", "маусымда", "шілдеде", "тамызда", "қыркүйекте", "қазанда", "қарашада", "желтоқсанда")
# What the bug looked like: the ADVISOR itself asserting a month the guest never named («С учётом сезона (в феврале)», «Принято: в феврале»,
# «(расчёт на февраль)»). A seasonal FACT («лучшее время — май–сентябрь», «в декабре — рождественские ярмарки») is legitimate content.
_MON_RU = "(?:%s)" % "|".join(_PREP)
_CLAIM = re.compile(
    r"учётом сезона \((?:в|во)\s+%s|учетом сезона \((?:в|во)\s+%s|принято:[^\n]*?\b(?:в|во)\s+%s|расч[её]т на (?:январь|февраль|март|апрель|май|июнь|июль|август|сентябрь|октябрь|ноябрь|декабрь)"
    r"|season \(in\s+(?:%s)\)|noted:[^\n]*?\bin\s+(?:%s)\b|priced for\s+(?:%s)\b|\((?:%s)\)\s*есептелген|қабылданды:[^\n]*?(?:%s)"
    % (_MON_RU, _MON_RU, _MON_RU, "|".join(_EN), "|".join(_EN), "|".join(_EN), "|".join(_KK_IN), "|".join(_KK_IN)), re.I)
_KK_LETTERS = set("әғқңөұүіһӘҒҚҢӨҰҮІҺ")
_RU_ONLY_IN_KK = ("принято", "подборка", "если хотите", "подскажите", "скажите", "чтобы посчитать", "какое из направлений")
_BROKEN_RE = re.compile(r"\b(?:none|nan|undefined|null)\b|traceback|[{}]|\[object")


def norm(text: str) -> str:
    return text.replace("\xa0", " ").replace(" ", " ").replace("ё", "е").replace("Ё", "Е").lower()


def month_named(turns: Iterable[str]) -> bool:
    text = norm(" ".join(turns))
    return any(s in text for s in _MONTH_STEMS) or bool(_DATE_RE.search(text))


def check_turn(lang: str, user_turns: list[str], reply: str, slots: Any, cards: int, a: dict, all_countries: dict[str, list[str]]) -> list[str]:
    """All problems found in one reply (empty list = pass)."""
    problems: list[str] = []
    text = norm(reply)
    first = norm(reply.split("\n\n")[0])
    # global checks
    if not reply.strip():
        return ["empty reply"]
    bad = _BROKEN_RE.search(text)
    if bad:
        problems.append(f"broken text: {bad.group(0)!r}")
    if not month_named(user_turns):
        m = _CLAIM.search(text)
        if m:
            problems.append(f"invented month: {m.group(0)!r}")
    letters = [c for c in reply if c.isalpha()]
    cyr = sum(1 for c in letters if "Ѐ" <= c <= "ӿ")
    if lang == "en" and cyr:
        problems.append(f"Cyrillic in an EN reply ({cyr} chars)")
    if lang in ("ru", "kk") and letters and cyr / len(letters) < 0.4:
        problems.append(f"reply is not in {lang}")
    if lang == "kk":
        if not any(c in _KK_LETTERS for c in reply):
            problems.append("KK reply without a single Kazakh letter")
        for ru in _RU_ONLY_IN_KK:
            if ru in text:
                problems.append(f"Russian phrase in a KK reply: {ru!r}")
    # dataset assertions
    if a.get("first_any") and not any(norm(k) in first for k in a["first_any"]):
        problems.append(f"first paragraph lacks any of {a['first_any']}")
    if a.get("any") and not any(norm(k) in text for k in a["any"]):
        problems.append(f"reply lacks any of {a['any'][:6]}")
    for k in a.get("all", []):
        if norm(k) not in text:
            problems.append(f"reply lacks {k!r}")
    for k in a.get("forbid", []):
        if norm(k) in text:
            problems.append(f"forbidden text present: {k!r}")
    if a.get("countries") == "all":
        missing = [n for n in all_countries[lang] if norm(n) not in text]
        if missing:
            problems.append(f"countries missing from the list: {missing}")
    if a.get("cards") == "none" and cards:
        problems.append(f"hotel cards shown ({cards}) for an informational turn")
    if a.get("cards") == "some" and not cards:
        problems.append("no hotel cards for a complete request")
    for field, want in (a.get("slots") or {}).items():
        got = getattr(slots, field, None)
        if isinstance(got, date):
            got = got.isoformat()
        if isinstance(want, list):
            got = list(got or [])
        if got != want:
            problems.append(f"slot {field}: expected {want!r}, got {got!r}")
    for field in a.get("slots_null", []):
        got = getattr(slots, field, None)
        if got not in (None, [], False, 0, ""):
            problems.append(f"slot {field} should be empty, got {got!r}")
    if a.get("budget_text") and norm(a["budget_text"]) not in text:
        problems.append(f"budget text {a['budget_text']!r} not shown")
    return problems


# ── running ──────────────────────────────────────────────────────────────────
def load(path: Path = DATA) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def load_corpus(which: str = "all") -> list[dict]:
    """The dialogues of one corpus ('v1' | 'v2') or of both ('all'); ids stay unique (d… for v1, n… for v2)."""
    names = list(CORPORA) if which == "all" else [which]
    return [d for n in names for d in load(CORPORA[n])]


def country_names() -> dict[str, list[str]]:
    import gen_dialogs_1000 as g
    return {"ru": [c[0] for c in g.C.values()], "kk": [c[2] for c in g.C.values()], "en": [c[4] for c in g.C.values()]}


def make_pipeline(tmp: str):
    os.environ["DATABASE_URL"] = "sqlite:///" + os.path.join(tmp, "corpus.db")
    os.environ.setdefault("ENVIRONMENT", "development")
    logging.disable(logging.CRITICAL)
    from fastapi.testclient import TestClient

    import main
    client = TestClient(main.app)
    client.__enter__()
    return client, client.app.state.pipeline


def run_corpus(dialogs: list[dict], pipeline, today: date = TODAY, loop: asyncio.AbstractEventLoop | None = None) -> list[dict]:
    from schemas import SessionState
    loop = loop or asyncio.new_event_loop()
    names = country_names()
    failures: list[dict] = []
    for d in dialogs:
        state = SessionState()
        lang = d["lang"]
        for i, text in enumerate(d["turns"]):
            try:
                resp, state = loop.run_until_complete(pipeline.handle(state, text, lang=lang, today=today))
            except Exception as exc:                                           # a crash is a failure, not an abort
                failures.append({"id": d["id"], "category": d["category"], "lang": lang, "turn": i, "text": text, "problems": [f"exception: {exc!r}"], "reply": ""})
                break
            probs = check_turn(lang, d["turns"][: i + 1], resp.reply, resp.slots, len(resp.results), d["assertions"][i], names)
            if probs:
                failures.append({"id": d["id"], "category": d["category"], "lang": lang, "turn": i, "text": text, "problems": probs, "reply": resp.reply})
    return failures


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--category", help="prefix of the category id, e.g. 05")
    ap.add_argument("--lang", choices=["ru", "kk", "en"])
    ap.add_argument("--show", type=int, default=0, help="print N failing turns with the reply")
    ap.add_argument("--out", help="write the failures as JSON lines")
    ap.add_argument("--corpus", choices=["v1", "v2", "all"], default="all")
    ap.add_argument("--data", help="an explicit .jsonl instead of --corpus")
    args = ap.parse_args()
    dialogs = load(Path(args.data)) if args.data else load_corpus(args.corpus)
    if args.category:
        dialogs = [d for d in dialogs if d["category"].startswith(args.category)]
    if args.lang:
        dialogs = [d for d in dialogs if d["lang"] == args.lang]
    with tempfile.TemporaryDirectory() as tmp:
        client, pipeline = make_pipeline(tmp)
        started = time.time()
        failures = run_corpus(dialogs, pipeline)
        elapsed = time.time() - started
        client.__exit__(None, None, None)
    total, bad_ids = Counter(d["category"] for d in dialogs), defaultdict(set)
    for f in failures:
        bad_ids[f["category"]].add(f["id"])
    print(f"{'category':34s} {'dialogs':>8s} {'passed':>7s} {'rate':>7s}")
    for cat in sorted(total):
        ok = total[cat] - len(bad_ids[cat])
        print(f"{cat:34s} {total[cat]:8d} {ok:7d} {100 * ok / total[cat]:6.1f}%")
    passed = len(dialogs) - sum(len(v) for v in bad_ids.values())
    print(f"{'TOTAL':34s} {len(dialogs):8d} {passed:7d} {100 * passed / len(dialogs):6.1f}%   ({elapsed:.1f}s)")
    kinds = Counter(re.sub(r"['\"\[].*", "", p)[:48] for f in failures for p in f["problems"])
    if kinds:
        print("\nproblem kinds:")
        for k, n in kinds.most_common(15):
            print(f"  {n:4d}  {k}")
    if args.out:
        Path(args.out).write_text("\n".join(json.dumps(f, ensure_ascii=False) for f in failures), encoding="utf-8")
    for f in failures[: args.show]:
        print(f"\n--- {f['id']} [{f['lang']}] turn {f['turn']}: {f['text']}\n    {f['problems']}\n    {f['reply'][:260]!r}")
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())
