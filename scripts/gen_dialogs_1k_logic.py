"""Deterministic generator of the ROUND 4 corpus: 1 000 multi-turn dialogues that test ONLY the conversational LOGIC
(the Conversational State Tracker), in RU / KK / EN.

    python scripts/gen_dialogs_1k_logic.py                                   # tests/data/synthetic_1k_logic.jsonl (seed 4000)
    python scripts/gen_dialogs_1k_logic.py --seed 4777 --total 500 --out /tmp/fresh.jsonl

Three behaviours, 1 000 unique dialogues (600 RU / 250 KK / 150 EN):
  01 comparison        400  «Мальдивы или Бали, что лучше?» → the bot COMPARES (visa, season, format, price) and saves NO country
                            → (optionally a question about the compared places) → the guest picks one → dates + party → hotel cards of that country
  02 focus_retention   400  «ищем тур на море» → the bot suggests 3 countries → «а виза нужна?» / «а кормят как?» / … → the answer is ONLY about the
                            suggested countries (no Turkey / UAE reference list) → (a comparison of two of the suggested) → a choice → cards
  03 sharp_jump        200  the bot suggests (often Asia) → «ну давай в Грецию» → the bot reacts to the change of direction (a country outside
                            the suggestions) and does not accept it silently → dates + party → cards of the NEW country (+ a second change of mind)

What the bot suggested is not known when the corpus is written, so those turns carry placeholders that the evaluator fills in from the
session state:  {r1.n} {r2.n} (name of the 1st / 2nd suggested country) and {r1.to} (the «в …» form). Assertion keys are documented in
eval_1k_logic.py.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import gen_dialogs_1000 as g1  # noqa: E402  (names of countries and resorts, months)
import gen_dialogs_10k_multiturn as g3  # noqa: E402  (message fragments: month / nights / party; typos)

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "tests" / "data" / "synthetic_1k_logic.jsonl"
SEED = 4000

#            name               total  ru   kk   en
SCENARIOS = [("01_comparison",      400, 240, 100, 60),
             ("02_focus_retention", 400, 240, 100, 60),
             ("03_sharp_jump",      200, 120, 50, 30)]
assert sum(s[1] for s in SCENARIOS) == 1000 and sum(s[2] for s in SCENARIOS) == 600
assert sum(s[3] for s in SCENARIOS) == 250 and sum(s[4] for s in SCENARIOS) == 150

C = g1.C
COUNTRY_POOL = ["Turkey", "Egypt", "UAE", "Thailand", "Vietnam", "Indonesia", "Greece", "Cyprus", "Montenegro", "Spain", "Maldives", "Sri Lanka", "Georgia", "Italy"]
RESORTS = ["Бали", "Пхукет", "Дубай", "Анталья", "Крит", "Фукуок", "Родос", "Дананг"]
JUMP_TO = ["Greece", "Spain", "Italy", "France", "Cyprus", "Montenegro", "Czechia", "Turkey", "Egypt", "UAE", "Georgia", "Hungary"]
TOPICS = ["visa", "meal", "flight", "season", "price"]
LANGS = ("ru", "kk", "en")


# ── places (a country or a resort the guest names) ───────────────────────────
def place(L: str, token: str) -> dict:
    """token is a catalogue country («Turkey») or a Russian resort name («Бали»)."""
    if token in C:
        r = C[token]
        return {"country": token, "n": g1.names(L, token), "to": g1.to_(L, token)}
    en, kk, country = g1.CITY[token]
    n = {"ru": token, "kk": kk, "en": en}[L]
    return {"country": country, "n": n, "to": n}


def two_or_three(rng: random.Random, k: int) -> list[str]:
    """k places of DIFFERENT countries (a country or its resort, never both)."""
    out: list[str] = []
    seen: set[str] = set()
    pool = COUNTRY_POOL + RESORTS
    while len(out) < k:
        t = g3.pick(rng, pool)
        c = t if t in C else g1.CITY[t][2]
        if c in seen:
            continue
        seen.add(c)
        out.append(t)
    return out


# ── phrase banks ─────────────────────────────────────────────────────────────
# {a} {b} {c} = names; {x} = a short purpose
CMP2 = {
    "ru": ["{a} или {b}, что лучше?", "что лучше — {a} или {b}", "сравните {a} и {b}", "{a} vs {b}", "{a} или {b}", "куда лучше поехать, {a} или {b}", "подскажите {a} или {b}, что выбрать",
           "{a} или {b}, что лучше {x}?", "в чём разница между {a} и {b}", "{a} или {b}? что порекомендуете", "где лучше, {a} или {b}", "{a} или {b} {x}, что скажете?",
           "что выбрать {x}: {a} или {b}", "помогите выбрать: {a} или {b}"],
    "kk": ["{a} немесе {b}, қайсысы жақсы?", "{a} мен {b} қайсысы жақсы", "{a} әлде {b}", "{a} немесе {b} қайсысы тиімді?", "{a} мен {b} салыстырып беріңізші", "{a} немесе {b}?",
           "{a} немесе {b} {x} қайсысы жақсы", "{a} мен {b} айырмашылығы қандай", "{a} әлде {b} қайсысын таңдаған дұрыс", "{a} немесе {b} қайсысы жақсырақ"],
    "en": ["{a} or {b}, which is better?", "which is better, {a} or {b}?", "{a} vs {b}", "{a} or {b}, which resort is better {x}?", "should we pick {a} or {b}?", "compare {a} and {b}",
           "{a} or {b}? which one would you recommend", "what's the difference between {a} and {b}", "{a} or {b}", "help me choose between {a} and {b}", "{a} versus {b}, which one is nicer {x}?",
           "{a} or {b} {x}, what do you think?"]}
CMP3 = {
    "ru": ["{a}, {b} или {c} — что лучше?", "{a} или {b} или {c}, что выбрать?", "сравните {a}, {b} и {c}", "{a} vs {b} vs {c}"],
    "kk": ["{a}, {b} немесе {c} қайсысы жақсы?", "{a} немесе {b} немесе {c} қайсысы тиімді", "{a}, {b} және {c} салыстырып беріңіз, қайсысы жақсы"],
    "en": ["{a}, {b} or {c} — which is better?", "{a} or {b} or {c}, which one should we pick?", "compare {a}, {b} and {c}, which is the best?", "{a} vs {b} vs {c}"]}
PURPOSE = {"ru": ["для медового месяца", "для отдыха с детьми", "для спокойного пляжного отдыха", "для отпуска"],
           "kk": ["бал айына", "балалармен демалуға", "тыныш жағажай демалысына"],
           "en": ["for a honeymoon", "for a family with kids", "for a relaxing beach holiday", "for snorkeling"]}
CHOOSE = {
    "ru": ["давай {n}", "ну тогда {n}", "выбираем {n}", "{n} хотим", "{n} наверное", "берём {n}", "{n} пусть будет", "едем — {n}", "ок, {n}", "тогда {n}"],
    "kk": ["{n} болсын", "онда {n}", "{n} таңдаймыз", "{n} қарайық", "{n} барайық", "жарайды, {n}"],
    "en": ["let's go with {n}", "{n} it is", "we choose {n}", "ok, {n} then", "I pick {n}", "{n} please", "let's do {n}", "then {n}"]}
Q = {
    "visa": {"ru": ["а виза нужна?", "виза нужна", "а визу делать надо", "что по визе", "нужна ли виза", "а виза там как", "визу надо?", "по визам что"],
             "kk": ["виза керек пе", "а виза қажет пе", "виза керек", "виза қажет пе"],
             "en": ["do I need a visa?", "what about visas", "is a visa required", "and visa?", "visa needed?"]},
    "meal": {"ru": ["а кормят как?", "а питание какое", "как там с питанием", "а питание входит", "а кормят там нормально", "а как кормят"],
             "kk": ["тамақтану қалай", "ол жақта тамақ қалай", "тамағы қалай"],
             "en": ["what about meals?", "how is the food there", "is food included", "and how do they feed you?", "what are the meals like"]},
    "flight": {"ru": ["сколько лёта?", "а лететь долго", "а перелёт сколько", "как долго лететь", "а сколько часов лёта"],
               "kk": ["қанша сағат ұшамыз", "ұшу қанша уақыт", "ұшу ұзақ па"],
               "en": ["how long is the flight?", "how many hours is the flight", "is it a long flight", "how long to fly there"]},
    "season": {"ru": ["а когда там лучше всего?", "а погода как", "когда лучше ехать", "а в какое время там сезон", "а сезон когда"],
               "kk": ["қашан жақсы", "ауа райы қалай", "қай мезгіл жақсы", "маусымы қашан"],
               "en": ["when is the best time to go?", "what is the weather like", "which season is best", "when is the season there"]},
    "price": {"ru": ["а по ценам как?", "сколько это примерно стоит", "а по деньгам что", "а цены какие"],
              "kk": ["бағасы қанша", "қанша тұрады", "бағасы қандай"],
              "en": ["how much does it cost?", "what about prices", "roughly how much is it", "how expensive is it"]}}
OPEN = {
    "ru": ["ищем тур на море", "хотим на море куда нибудь", "куда на море поехать", "посоветуйте куда лететь отдыхать", "хочу в отпуск куда посоветуете", "куда съездить отдохнуть", "хотим отдохнуть на море, подскажите"],
    "kk": ["теңізге қайда барсақ екен", "демалуға қайда барамыз", "қайда демалуға болады кеңес беріңіз", "теңізге бару үшін тур іздеп отырмыз"],
    "en": ["where should we go to the sea", "suggest a beach holiday", "any ideas where to go on holiday", "we are looking for a tour by the sea"]}
OPEN_ASIA = {
    "ru": ["хочу куда-нибудь в Азию", "посоветуйте что-нибудь в Азии", "хотим в Азию отдохнуть", "в Азию хочется, куда лучше"],
    "kk": ["Азияға барғымыз келеді", "Азияда демалғымыз келеді", "Азияға қайда барған дұрыс"],
    "en": ["we want to go somewhere in Asia", "suggest something in Asia", "somewhere in Asia, any ideas?", "looking for a holiday in Asia"]}
JUMP = {
    "ru": ["ну давай {to}", "а может лучше {to}", "хм, давайте {to}", "не, {to} хочу", "а поехали {to}", "ну тогда {to}", "знаете, {to} лучше"],
    "kk": ["{to} барайық", "жоқ, {to} барамыз", "онда {to} қарайық", "ал {to} барсақ қайтеді", "{to} барғымыз келеді"],
    "en": ["ok let's do {n}", "actually {n} sounds better", "hmm, how about {n}", "no, I want {n}", "then let's go to {n}", "ok, {n} please"]}
SWITCH = {
    "ru": ["не, давай лучше {to}", "ой, передумали, лучше {to}", "а знаешь, лучше {to}", "отмена, едем {to}", "всё-таки {to}"],
    "kk": ["жоқ, {to} барайық", "ой, ойымыз өзгерді, {to} барайық", "{to} барамыз"],
    "en": ["no, let's go to {n} instead", "oh we changed our mind, {n} please", "actually {n} would be better", "scrap that, {n} then"]}
CMP_OF_SUGGESTED = {
    "ru": ["{r1.n} или {r2.n}, что лучше?", "а что лучше, {r1.n} или {r2.n}", "сравните {r1.n} и {r2.n}", "{r1.n} vs {r2.n}", "{r1.n} или {r2.n}"],
    "kk": ["{r1.n} немесе {r2.n}, қайсысы жақсы?", "{r1.n} мен {r2.n} қайсысы жақсы", "{r1.n} немесе {r2.n} қайсысы тиімді"],
    "en": ["{r1.n} or {r2.n}, which is better?", "which is better, {r1.n} or {r2.n}?", "{r1.n} vs {r2.n}", "compare {r1.n} and {r2.n}"]}
CHOOSE_R1 = {
    "ru": ["давай {r1.n}", "ну тогда {r1.n}", "выбираем {r1.n}", "{r1.n} хотим", "берём {r1.n}"],
    "kk": ["{r1.n} болсын", "онда {r1.n}", "{r1.n} таңдаймыз"],
    "en": ["let's go with {r1.n}", "{r1.n} it is", "we choose {r1.n}", "ok, {r1.n} then"]}
NO_PUNCT_END = {"ru": ["", "", " плиз", " пожалуйста", " ))"], "kk": ["", "", " рахмет", " ))"], "en": ["", "", " pls", " thanks"]}


class B:
    """One dialogue under construction."""

    def __init__(self, rng: random.Random, lang: str, typo: float):
        self.rng, self.L, self.typo = rng, lang, typo
        self.turns: list[str] = []
        self.asserts: list[dict] = []
        self.h = g3.Dlg(rng, lang, typo=0.0)            # message fragments (month / nights / party)

    def say(self, text: str, a: dict, *, clean: bool = False) -> None:
        r = self.rng
        text = g3.mess(r, text, self.typo) if self.typo and not clean else text
        if r.random() < 0.2:
            text = g3.cap(text)
        if r.random() < 0.2:
            text += g3.pick(r, NO_PUNCT_END[self.L])
        self.turns.append(text.strip())
        self.asserts.append(a)

    def fmt(self, bank: dict, **kw) -> str:
        return g3.pick(self.rng, bank[self.L]).format(**kw)

    def raw(self, bank: dict) -> str:
        """A template with {r1.n} / {r2.n} placeholders, filled in by the evaluator from the session state."""
        return g3.pick(self.rng, bank[self.L])

    # ── turns ──
    def compare(self, tokens: list[str], *, month: int | None = None, extra: dict | None = None) -> list[str]:
        L, r = self.L, self.rng
        ps = [place(L, t) for t in tokens]
        x = g3.pick(r, PURPOSE[L])
        if len(ps) == 3:
            text = self.fmt(CMP3, a=ps[0]["n"], b=ps[1]["n"], c=ps[2]["n"])
        else:
            text = self.fmt(CMP2, a=ps[0]["n"], b=ps[1]["n"], x=x)
        a = {"kind": "compare", "places": [p["country"] for p in ps], "dest_null": True, "cards": "none"}
        if month:
            text += (", " if L != "en" else ", ") + self.h.f_month(month)
            a["slots"] = {"travel_month": month}
        a.update(extra or {})
        self.say(text, a)
        return [p["country"] for p in ps]

    def focus_q(self, topic: str, source: str, places: list[str] | None = None) -> None:
        a = {"kind": "focus", "topic": topic, "from": source, "dest_null": True, "cards": "none"}
        if places:
            a["places"] = places
        self.say(g3.pick(self.rng, Q[topic][self.L]), a)

    def choose(self, token: str, source: str, *, expect_pivot: bool | None = None, month: int | None = None) -> str:
        p = place(self.L, token)
        text = self.fmt(CHOOSE, n=p["n"])
        a = {"kind": "choose", "from": source, "slots": {"destination_country": p["country"]}, "cards": "none"}
        self.say(text, a)
        return p["country"]

    def book(self, country: str, *, month: int | None, nights: int, adults: int, ages: list[int], not_in_reply: list[str] | None = None) -> None:
        h, r = self.h, self.rng
        frags = []
        if not month:
            raise ValueError("a month is needed")
        frags.append(h.f_month(month))
        frags.append(h.f_nights(nights))
        frags.append(h.f_party(adults, ages))
        if r.random() < 0.5:
            r.shuffle(frags)
        sep = g3.pick(r, [", ", " и "] if self.L == "ru" else [", ", " және "] if self.L == "kk" else [", ", " and "])   # never a bare space: «я один» + «недели на две» is ambiguous for a human too
        text = sep.join(frags)
        match = {"country": country, "nights": nights, "adults": adults, "children": len(ages)}
        if ages:
            match["ages"] = list(ages)
        if not_in_reply:
            match["not_in_reply"] = not_in_reply
        a = {"kind": "book", "cards": "some", "match": match,
             "slots": {"destination_country": country, "nights": nights, "adults": adults, "travel_month": month}}
        self.say(text, a)

    def result(self, scenario: str) -> dict:
        return {"category": scenario, "lang": self.L, "turns": self.turns, "assertions": self.asserts}


def rnd_trip(r: random.Random) -> tuple[int, int, int, list[int]]:
    month = r.randint(3, 11)
    nights = g3.pick(r, [5, 6, 7, 8, 9, 10, 12, 14])
    adults = g3.pick(r, [1, 2, 2, 2, 3, 4])
    ages = [r.randint(2, 11)] if r.random() < 0.3 else []
    return month, nights, adults, ages


# ── scenario 01: comparison ──────────────────────────────────────────────────
def sc_comparison(b: B) -> None:
    r = b.rng
    month, nights, adults, ages = rnd_trip(r)
    k = 3 if r.random() < 0.12 else 2
    tokens = two_or_three(r, k)
    told_month = r.random() < 0.3
    compared = b.compare(tokens, month=month if told_month else None)
    if r.random() < 0.18:                                       # the guest asks to compare ANOTHER pair first
        tokens = two_or_three(r, 2)
        compared = b.compare(tokens)
    if r.random() < 0.45:                                       # a question about the compared places: answered for them only
        b.focus_q(g3.pick(r, TOPICS), "compared", compared)
    pick_i = r.randrange(len(tokens))
    chosen = b.choose(tokens[pick_i], "compared")
    b.book(chosen, month=month, nights=nights, adults=adults, ages=ages)


# ── scenario 02: focus retention ─────────────────────────────────────────────
def sc_focus(b: B) -> None:
    r = b.rng
    month, nights, adults, ages = rnd_trip(r)
    asia = r.random() < 0.25
    open_text = g3.pick(r, OPEN_ASIA[b.L] if asia else OPEN[b.L])
    told_month = r.random() < 0.3
    a = {"kind": "recs", "dest_null": True, "cards": "none", "slots_null": ["destination_country"]}
    if told_month:
        open_text += ", " + b.h.f_month(month)
        a["slots"] = {"travel_month": month}
    b.say(open_text, a, clean=asia)                              # the region word itself is never mistyped
    if asia:
        b.asserts[-1]["region"] = "asia"
    topics = r.sample(TOPICS, r.choice([1, 2, 2, 3]))
    for t in topics:
        b.focus_q(t, "suggested")
    tail = r.random()
    if tail < 0.35:                                            # compare two of the suggested, then choose one of them
        b.say(b.raw(CMP_OF_SUGGESTED), {"kind": "compare", "places_from": "suggested2", "dest_null": True, "cards": "none"})
        b.say(b.raw(CHOOSE_R1), {"kind": "choose", "from": "suggested", "choose_ref": "r1", "cards": "none"})
        b.book("@r1", month=month, nights=nights, adults=adults, ages=ages)
    elif tail < 0.7:                                           # picks the first suggested one straight away
        b.say(b.raw(CHOOSE_R1), {"kind": "choose", "from": "suggested", "choose_ref": "r1", "cards": "none"})
        b.book("@r1", month=month, nights=nights, adults=adults, ages=ages)
    # else: the guest leaves after the answers — the dialogue ends on the focused answers


# ── scenario 03: sharp jump ──────────────────────────────────────────────────
def sc_jump(b: B) -> None:
    r = b.rng
    month, nights, adults, ages = rnd_trip(r)
    asia = r.random() < 0.7
    open_text = g3.pick(r, OPEN_ASIA[b.L] if asia else OPEN[b.L])
    a = {"kind": "recs", "dest_null": True, "cards": "none", "slots_null": ["destination_country"]}
    if asia:
        a["region"] = "asia"
    b.say(open_text, a, clean=asia)
    if r.random() < 0.35:
        b.focus_q(g3.pick(r, TOPICS), "suggested")
    X = g3.pick(r, JUMP_TO)
    px = place(b.L, X)
    b.say(g3.pick(r, JUMP[b.L]).format(to=px["to"], n=px["n"]),
          {"kind": "jump", "slots": {"destination_country": X}, "cards": "none", "jump_country": X})
    final = X
    old: list[str] = []
    if r.random() < 0.3:                                       # a second change of mind
        Y = g3.pick(r, [k for k in JUMP_TO if k != X])
        py = place(b.L, Y)
        b.say(g3.pick(r, SWITCH[b.L]).format(to=py["to"], n=py["n"]), {"kind": "switch", "slots": {"destination_country": Y}, "cards": "none"})
        old = [g1.names(L, X).lower() for L in LANGS]
        final = Y
    b.book(final, month=month, nights=nights, adults=adults, ages=ages, not_in_reply=old)


SC_FN = {"01": sc_comparison, "02": sc_focus, "03": sc_jump}


def build(seed: int = SEED, total: int = 1000, exclude: set | None = None) -> list[dict]:
    scale = total / 1000
    seen: set = set(exclude or ())
    out: list[dict] = []
    idx = 0
    for sc in SCENARIOS:
        for lang, n in zip(LANGS, sc[2:]):
            n = round(n * scale)
            rng = random.Random(f"{seed}-{sc[0]}-{lang}")
            got, tries = 0, 0
            while got < n:
                tries += 1
                if tries > n * 80:
                    raise RuntimeError(f"cannot make {n} unique dialogues for {sc[0]}/{lang}")
                b = B(rng, lang, typo=0.03)
                SC_FN[sc[0][:2]](b)
                d = b.result(sc[0])
                key = (lang, tuple(d["turns"]))
                if key in seen:
                    continue
                seen.add(key)
                idx += 1
                d["id"] = f"l{idx:04d}"
                out.append(d)
                got += 1
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=SEED)
    ap.add_argument("--total", type=int, default=1000)
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--disjoint-from", help="a .jsonl whose dialogues must not be repeated")
    args = ap.parse_args()
    exclude = None
    if args.disjoint_from:
        exclude = {(d["lang"], tuple(d["turns"])) for d in map(json.loads, Path(args.disjoint_from).read_text(encoding="utf-8").splitlines())}
    data = build(args.seed, args.total, exclude)
    Path(args.out).write_text("\n".join(json.dumps(d, ensure_ascii=False) for d in data) + "\n", encoding="utf-8")
    print(f"{len(data)} dialogues -> {args.out}", dict(Counter(d["lang"] for d in data)), dict(Counter(d["category"] for d in data)),
          "turns:", sum(len(d["turns"]) for d in data))


if __name__ == "__main__":
    main()
