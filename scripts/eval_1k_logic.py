"""Round 4 evaluator: the 1 000 LOGIC dialogues of tests/data/synthetic_1k_logic.jsonl through the REAL pipeline.handle with the session state kept.

Unlike the earlier corpora, what the bot suggests is not known when the corpus is written, so the assertions are checked against the SESSION
STATE (`SessionState.last_suggested_countries`) that the previous turn left behind. Hard assertions per turn kind:

  recs      the bot suggested 2-3 catalogue countries (all named in the reply, all Asian if the guest asked for Asia), they are remembered in
            `last_suggested_countries`, NO destination is saved and no hotel cards are shown
  compare   ≥2 places joined by «или / or / vs / немесе / мен»: `destination_country` stays NULL (slot and session), every compared country is in
            the reply together with visa and season, no «Принято: <country>», no hotel cards; the compared countries become the focus
  focus     a clarifying question (visa / meals / flight / season / price) with no country in it: the answer names ALL the countries just
            suggested (or compared) and NOT A SINGLE other catalogue country; the topic is really answered; `destination_country` stays NULL
  choose    the guest picks one of the suggested / compared countries: the slot is that country, NO «another format» remark, the focus is dropped
  jump      the guest names a country that is NOT among the suggested ones: the slot is that country AND the reply reacts to the change of
            direction (a marker per language); a country that WAS suggested gets no such remark
  switch    a second change of mind: the new country is saved
  book      dates + nights + party: hotel cards of the final country / nights / party, the dropped country does not leak into the reply

Placeholders in the corpus: {r1.n} / {r2.n} = names of the 1st / 2nd suggested country (guest's language), "@r1" in a country field.

    python scripts/eval_1k_logic.py                      # all 1 000 dialogues, all CPU cores
    python scripts/eval_1k_logic.py --scenario 02 --lang kk --limit 100
    python scripts/eval_1k_logic.py --cause "focus|other country" --show 8
    python scripts/eval_1k_logic.py --data /tmp/fresh.jsonl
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
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "tests" / "data" / "synthetic_1k_logic.jsonl"
TODAY = date(2026, 12, 5)
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import eval_10k_multiturn as ev10  # noqa: E402  (check_cards, report)
import gen_dialogs_1000 as g1  # noqa: E402
import train_eval_1000 as te  # noqa: E402
from agents import knowledge as kb  # noqa: E402
from agents import messages as msg  # noqa: E402
from agents import textnorm  # noqa: E402
from agents.knowledge_kk import KK_DESTS  # noqa: E402

ASIA = {"Thailand", "Vietnam", "Indonesia", "Maldives", "Sri Lanka"}
PIVOT = {"ru": "другой формат", "en": "different kind of holiday", "kk": "мүлде басқа формат"}
TOPIC_KW = {
    "visa": ["виз", "visa", "шенген", "schengen"],
    "meal": ["питани", "all inclusive", "завтрак", "meal", "board", "тамақ", "all-inclusive"],
    "flight": ["лёта", "лета", "перелёт", "перелет", "в пути", "flight", "ұшу", "ұшақ"],
    "season": ["сезон", "season", "маусым", "лучшее время", "best time", "best season"],
    "price": ["₸", "цен", "price", "баға", "тенге", "стоим", "pric"],
}
CMP_KW = {"visa": ["виз", "visa", "шенген"], "season": ["сезон", "season", "маусым"]}


def load(path: Path = DATA) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


# ── country mentions in a reply ──────────────────────────────────────────────
def _stem(name: str) -> str:
    n = te.norm(re.sub(r"\s*\(.*?\)", "", name)).strip()
    return n[:-1] if len(n) >= 6 else n


def _build_mentions() -> dict[str, list[re.Pattern]]:
    out: dict[str, set[str]] = {}
    for c in msg.COUNTRY_NAMES["en"]:
        if c == "Europe":
            continue
        names = {msg.COUNTRY_NAMES[lg].get(c, "") for lg in ("ru", "en", "kk")}
        if c in g1.C:
            r = g1.C[c]
            names |= {r[0], r[2], r[4], *r[6], r[7]}
        out.setdefault(c, set()).update(n for n in names if n)
    for d in kb.DESTINATIONS.values():
        if d.country:
            out.setdefault(d.country, set()).update(n for n in (d.ru, d.en, KK_DESTS[d.key]["name"], d.city_name or "") if n)
    for ru, (en, kk, country) in g1.CITY.items():
        if country in out:
            out[country].update({ru, en, kk})
    pats: dict[str, list[re.Pattern]] = {}
    for c, names in out.items():
        forms = {(_stem(n), len(te.norm(re.sub(r"\s*\(.*?\)", "", n)).strip()) < 6) for n in names if _stem(n)}
        # a short name («Nice», «Rome») must match as a whole word: «the nicest months» is not France
        pats[c] = [re.compile(r"(?<!\w)" + re.escape(s) + (r"(?!\w)" if exact else "")) for s, exact in sorted(forms) if len(s) >= 3]
    return pats


MENTIONS = _build_mentions()


def mentioned(text_norm: str) -> set[str]:
    return {c for c, pats in MENTIONS.items() if any(p.search(text_norm) for p in pats)}


# ── placeholders ─────────────────────────────────────────────────────────────
def fill(text: str, lang: str, focus: list[str]) -> str | None:
    """None when a placeholder cannot be filled (the bot suggested fewer than two countries)."""
    for i, key in ((1, "r1"), (2, "r2")):
        if "{" + key in text:
            if len(focus) < i or focus[i - 1] not in g1.C:
                return None
            text = text.replace("{" + key + ".n}", g1.names(lang, focus[i - 1])).replace("{" + key + ".to}", g1.to_(lang, focus[i - 1]))
    return text


def deref(value, focus: list[str]):
    if isinstance(value, str) and value.startswith("@r"):
        i = int(value[2:]) - 1
        return focus[i] if i < len(focus) else value
    if isinstance(value, dict):
        return {k: deref(v, focus) for k, v in value.items()}
    if isinstance(value, list):
        return [deref(v, focus) for v in value]
    return value


# ── the checks of one turn ───────────────────────────────────────────────────
def check_logic(a: dict, lang: str, reply: str, resp, state, prev_focus: list[str]) -> list[str]:
    kind = a.get("kind")
    text = te.norm(reply)
    probs: list[str] = []
    ctx = state.context
    new_focus = list(getattr(state, "last_suggested_countries", []))
    if a.get("dest_null") and (resp.slots.destination_country is not None or ctx.destination_country is not None):
        probs.append(f"dest saved during {kind}: slot={resp.slots.destination_country!r} session={ctx.destination_country!r}")

    if kind == "recs":
        if not 2 <= len(new_focus) <= 3:
            probs.append(f"last_suggested_countries not stored: {new_focus}")
        absent = [c for c in new_focus if c not in mentioned(text)]
        if absent:
            probs.append(f"suggested {absent} not named in the reply")
        if a.get("region") == "asia" and set(new_focus) - ASIA:
            probs.append(f"Asia requested, suggested non-Asian {sorted(set(new_focus) - ASIA)}")

    elif kind == "compare":
        places = a.get("places") or (prev_focus[:2] if a.get("places_from") else [])
        if a.get("places_from") and len(prev_focus) < 2:
            probs.append("nothing was suggested before the comparison")
        absent = [c for c in places if c not in mentioned(text)]
        if absent:
            probs.append(f"compared {absent} missing from the reply")
        for kw_name, kws in CMP_KW.items():
            if not any(k in text for k in kws):
                probs.append(f"comparison lacks {kw_name}")
        for c in places:
            for pat in MENTIONS.get(c, []):
                if re.search(r"(?:принято|noted|қабылданды)\s*:\s*" + pat.pattern.replace("(?<!\\w)", ""), text):
                    probs.append(f"the first place was accepted as the destination ({c})")
                    break
        if set(new_focus) != set(places):
            probs.append(f"focus after the comparison {new_focus}, expected {places}")

    elif kind == "focus":
        allowed = list(prev_focus) if a.get("from") == "suggested" else list(a.get("places") or [])
        if not allowed:
            probs.append("no focus stored from the previous turn")
        else:
            seen = mentioned(text)
            missing = [c for c in allowed if c not in seen]
            extra = sorted(seen - set(allowed))
            if missing:
                probs.append(f"answer lacks suggested {missing}")
            if extra:
                probs.append(f"other country mentioned: {extra}")
            if not any(k in text for k in TOPIC_KW[a["topic"]]):
                probs.append(f"topic {a['topic']} not answered")
            if list(new_focus) != list(prev_focus if a.get("from") == "suggested" else new_focus):
                probs.append(f"focus changed by a clarifying question: {prev_focus} -> {new_focus}")

    elif kind in ("choose", "jump", "switch"):
        country = (a.get("slots") or {}).get("destination_country")
        has_pivot = PIVOT[lang] in text
        if kind == "choose" and has_pivot:
            probs.append(f"«another format» remark for a country that WAS suggested ({country})")
        if kind == "jump":
            if country not in prev_focus and not has_pivot:
                probs.append(f"{country} is outside the suggested {prev_focus} but the bot accepted it silently")
            if country in prev_focus and has_pivot:
                probs.append(f"pivot remark for {country} which was suggested")
        if new_focus:
            probs.append(f"focus not dropped after the guest chose: {new_focus}")
    return probs


def cause_of(kind: str, problem: str) -> str:
    p = problem
    if p.startswith("dest saved"):
        return f"{kind}|dest saved"
    if p.startswith("other country"):
        return f"{kind}|other country"
    if p.startswith("slot ") and "should be empty" in p:
        return f"{kind}|slot_not_empty:" + p.split()[1]
    if p.startswith("slot "):
        return f"{kind}|slot:" + p.split()[1].rstrip(":")
    if "silently" in p:
        return f"{kind}|silent accept"
    return f"{kind}|" + re.sub(r"[\[\{'].*", "", p)[:34].strip()


def run_chunk(args: tuple) -> dict:
    dialogs, = args
    from schemas import SessionState
    tmp = tempfile.mkdtemp()
    _client, pipeline = te.make_pipeline(tmp)
    loop = asyncio.new_event_loop()
    names = te.country_names()
    fails: list[dict] = []
    turns = 0
    for d in dialogs:
        state = SessionState()
        lang = d["lang"]
        sent: list[str] = []
        ref: list[str] = []                                  # the last non-empty suggestion: «@r1» / {r1.n} point at it even after the guest chose
        for i, raw in enumerate(d["turns"]):
            prev_focus = list(getattr(state, "last_suggested_countries", []))
            ref = prev_focus or ref
            a = deref(d["assertions"][i], ref)
            kind = a.get("kind", "?")
            text = fill(raw, lang, ref)
            turns += 1
            if text is None:
                fails.append({"id": d["id"], "scenario": d["category"], "lang": lang, "turn": i, "kind": kind, "cause": f"{kind}|fewer than two suggested", "text": raw,
                              "problems": [f"the bot suggested {prev_focus}: a comparison of two of them is impossible"], "reply": "", "history": sent})
                break
            sent.append(text)
            try:
                resp, state = loop.run_until_complete(pipeline.handle(state, text, lang=lang, today=TODAY))
            except Exception as exc:
                fails.append({"id": d["id"], "scenario": d["category"], "lang": lang, "turn": i, "kind": kind, "cause": f"{kind}|exception", "text": text,
                              "problems": [f"exception: {exc!r}"], "reply": "", "history": sent})
                break
            base = {k: v for k, v in a.items() if k in ("slots", "slots_null", "cards")}
            probs = te.check_turn(lang, [textnorm.fix_typos(t) for t in sent], resp.reply, resp.slots, len(resp.results), base, names)
            probs += ev10.check_cards(a, resp, te.norm(resp.reply))
            probs += check_logic(a, lang, resp.reply, resp, state, prev_focus)
            if probs:
                fails.append({"id": d["id"], "scenario": d["category"], "lang": lang, "turn": i, "kind": kind, "cause": cause_of(kind, probs[0]), "text": text,
                              "problems": probs, "reply": resp.reply, "history": list(sent), "focus_before": prev_focus})
                break
    return {"fails": fails, "turns": turns, "dialogs": len(dialogs)}


def evaluate(dialogs: list[dict], jobs: int | None = None) -> tuple[list[dict], int]:
    jobs = jobs or max(1, (os.cpu_count() or 2))
    if jobs == 1 or len(dialogs) < 40:
        parts = [run_chunk((dialogs,))]
    else:
        size = max(10, len(dialogs) // (jobs * 4))
        chunks = [(dialogs[i:i + size],) for i in range(0, len(dialogs), size)]
        with mp.get_context("fork").Pool(jobs) as pool:
            parts = pool.map(run_chunk, chunks, chunksize=1)
    return [f for p in parts for f in p["fails"]], sum(p["turns"] for p in parts)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(DATA))
    ap.add_argument("--scenario")
    ap.add_argument("--lang", choices=["ru", "kk", "en"])
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--jobs", type=int, default=0)
    ap.add_argument("--examples", type=int, default=2)
    ap.add_argument("--cause")
    ap.add_argument("--show", type=int, default=0)
    ap.add_argument("--out")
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
    ev10.report(dialogs, fails, turns, time.time() - t0, args.examples, args.cause, args.show)
    if args.out:
        Path(args.out).write_text("\n".join(json.dumps(f, ensure_ascii=False) for f in fails) + "\n", encoding="utf-8")
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
