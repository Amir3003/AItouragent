"""Round 5: 150 control dialogues for the ADVISORY layer (64 reference countries) + the two edge-parser bugs — generator AND evaluator in one file.

    python scripts/gen_eval_150_advisory.py            # build the dialogues in memory, run them through the REAL pipeline, print N/150
    python scripts/gen_eval_150_advisory.py --write    # (re)write tests/data/synthetic_150_advisory.jsonl
    python scripts/gen_eval_150_advisory.py --data tests/data/synthetic_150_advisory.jsonl --show 5

150 dialogues: 75 RU / 40 KK / 35 EN. Every one of the 64 advisory countries appears at least once (availability, visa, flight, season, a direct
wish, a booking attempt), plus the places the guest names instead of the country (Zanzibar, Samarkand, Punta Cana, Goa…), the telegraphic catalogue
question («20 catalog where?»), «info from X to Y» routes of a reference country and a catalogue country, closed / unsafe directions, and a
two-turn flow in which the guest leaves the reference country for a catalogue analogue and gets real hotel cards.

Hard assertions per turn (`kind`):
  ref     the answer names the country (or the place) in the guest's language, says honestly there is no online hotel calculation, gives the
          visa regime of the data (class keyword), the flight hours, the season, the kind of holiday, EVERY catalogue analogue with a price in ₸
          and the manager offer; the asked fact comes first; NO destination is saved, NO hotel cards, NO departure city, no «departures from …» error
  pair    «info from Japan to Italy»: both places are in the reply with their reference / catalogue conditions; no destination saved; the departure
          city stays empty; no «departures from <country>» message; no hotel cards
  catalog «20 catalog where?»: the overview of the catalogue (20 countries, 22 destinations, 110 hotels), not the stub about a missing month
  unsafe  a closed / unsafe direction (Afghanistan, South Sudan…): a polite refusal «we do not form tours», safe catalogue analogues with a price
  book    the guest picks a catalogue analogue after the reference: the slot is that country and the hotel cards belong to it
"""

from __future__ import annotations

import argparse
import asyncio
import json
import random
import re
import sys
import tempfile
import time
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "tests" / "data" / "synthetic_150_advisory.jsonl"
TODAY = date(2026, 12, 5)
SEED = 5000
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import geo  # noqa: E402
from agents import knowledge_advisory as kba  # noqa: E402
from agents import messages as msg  # noqa: E402

ADV = kba.ADVISORY_COUNTRIES
KEYS = list(ADV)                                  # 64, in the order of the data file
CAT = ["Turkey", "UAE", "Thailand", "Vietnam", "Georgia", "Sri Lanka", "Spain", "Italy", "France", "Greece", "Czechia", "Montenegro", "Egypt", "Indonesia",
       "Maldives", "Cyprus", "Hungary", "Austria", "Germany"]
CAT_RU = {"Turkey": "Турцию", "UAE": "ОАЭ", "Thailand": "Таиланд", "Vietnam": "Вьетнам", "Georgia": "Грузию", "Sri Lanka": "Шри-Ланку", "Spain": "Испанию",
          "Italy": "Италию", "France": "Францию", "Greece": "Грецию", "Czechia": "Чехию", "Montenegro": "Черногорию", "Egypt": "Египет", "Indonesia": "Индонезию",
          "Maldives": "Мальдивы", "Cyprus": "Кипр", "Hungary": "Венгрию", "Austria": "Австрию", "Germany": "Германию", "Argentina": "Аргентину"}
CAT_KK = {"Turkey": "Түркия", "UAE": "БАӘ", "Thailand": "Тайланд", "Vietnam": "Вьетнам", "Georgia": "Грузия", "Sri Lanka": "Шри-Ланка", "Spain": "Испания",
          "Italy": "Италия", "France": "Франция", "Greece": "Грекия", "Czechia": "Чехия", "Montenegro": "Черногория", "Egypt": "Мысыр", "Indonesia": "Индонезия",
          "Maldives": "Мальдив", "Cyprus": "Кипр", "Hungary": "Венгрия", "Austria": "Австрия", "Germany": "Германия", "Argentina": "Аргентина"}
CAT_EN = {k: k for k in CAT}
CAT_EN["Argentina"] = "Argentina"

# the unique way the answer says «this is the visa regime» for each class of the data (independent of the wording code)
VISA_KW = {
    "free": {"ru": ["безвиз"], "en": ["visa-free"], "kk": ["визасыз"]},
    "free?": {"ru": ["безвиз"], "en": ["visa-free"], "kk": ["визасыз"]},
    "arrival": {"ru": ["по прилёту"], "en": ["on arrival"], "kk": ["келген кезде"]},
    "evisa": {"ru": ["электронная виза"], "en": ["electronic visa"], "kk": ["электрондық виза"]},
    "visa": {"ru": ["национальная виза"], "en": ["national visa"], "kk": ["ұлттық виза"]},
    "schengen": {"ru": ["шенген"], "en": ["schengen"], "kk": ["шенген"]},
    "check": {"ru": ["менеджер уточнит"], "en": ["manager confirms"], "kk": ["нақтылайды"]},
}
HONEST = {"ru": ["нет в нашем онлайн-каталоге", "автоматического расчёта"], "en": ["not in our online catalogue", "no automatic hotel calculation"],
          "kk": ["онлайн-каталогымызда жоқ", "автоматты есептеу жоқ"]}
LABELS = {"visa": {"ru": "виза:", "en": "visa:", "kk": "виза:"}, "flight": {"ru": "перелет:", "en": "flight:", "kk": "ұшу:"},
          "season": {"ru": "сезон:", "en": "season:", "kk": "маусым:"}}
MANAGER = {"ru": "менеджер", "en": "manager", "kk": "менеджер"}
REFUSAL = {"ru": "туры не формируем", "en": "do not put together tours", "kk": "тур құрастырмаймыз"}
DEPARTURE_ERR = ["вылет из «", "departures from \"", "қаласынан ұшу әзірге қолжетімсіз", "aren't available yet"]
STUB = ["not named a month", "не назвали месяц", "ай атамадыңыз", "popular options"]


# ── names in the guest's language ────────────────────────────────────────────
def acc_ru(name: str) -> str:
    """Accusative of a Russian country name («Японию», «Южную Корею», «Мальту», «Танзанию»); unchanged when it does not decline."""
    parts = name.split()
    out = []
    for w in parts:
        if w.endswith("ная") or w.endswith("ая") and len(w) > 4:
            w = w[:-2] + "ую"
        elif w.endswith("ия") or w.endswith("ья"):
            w = w[:-1] + "ю"
        elif w.endswith("а") and w not in ("Мальта",) and not w.endswith("ка"):
            w = w[:-1] + "у"
        elif w in ("Мальта",):
            w = "Мальту"
        elif w.endswith("ка"):
            w = w[:-1] + "у"
        out.append(w)
    return " ".join(out)


def name_in(key: str, lang: str) -> str:
    a = ADV[key]
    return a.key if lang == "en" else a.kk if lang == "kk" else a.ru


def name_to(key: str, lang: str) -> str:
    """The name as the guest types it after «в / to» (no Kazakh suffix: a bare name is how the guests type it too)."""
    if lang == "ru":
        n = ADV[key].ru
        return {"США": "США", "ЮАР": "ЮАР", "Босния и Герцеговина": "Боснию и Герцеговину"}.get(n, acc_ru(n))
    return name_in(key, lang)


def pretty(s: str) -> str:
    return s


# ── the questions ────────────────────────────────────────────────────────────
ASKS = ("avail", "visa", "flight", "season", "desire", "booking")
TEMPLATES = {
    "ru": {
        "avail": ["{n} есть?", "У вас есть {n}?", "А {n} вы продаёте?", "{n} в каталоге есть?"],
        "visa": ["Нужна ли виза в {to}?", "{n} — виза нужна?", "Какая виза нужна для поездки в {to}?"],
        "flight": ["{n}: сколько лететь?", "Сколько лететь в {to} из Астаны?", "{n}: сколько часов лёта?"],
        "season": ["Когда лучше ехать в {to}?", "{n}: когда лучший сезон?", "В какое время года лучше в {to}?"],
        "desire": ["Хочу в {to}", "Хотим поехать в {to}", "Думаем про {to}, подскажете?"],
        "booking": ["Хочу тур в {to} на 7 ночей в мае, нас двое", "{n} на 10 ночей в июле, нас трое", "Тур в {to} в сентябре, двое взрослых"],
    },
    "kk": {
        "avail": ["{n} бар ма?", "Сізде {n} бар ма?", "{n} бағыты бар ма?"],
        "visa": ["{n} үшін виза керек пе?", "{n} виза керек пе?", "{n}: виза қажет пе?"],
        "flight": ["{n} қанша сағат ұшады?", "{n} ұшу қанша уақыт?", "{n}: ұшақпен қанша сағат?"],
        "season": ["{n} қай мезгілде барған жақсы?", "{n} қашан барған дұрыс?", "{n}: ең жақсы маусым қашан?"],
        "desire": ["{n} бағытына барғым келеді", "{n} туралы айтып беріңізші", "Біз {n} бағытын қарастырып жатырмыз"],
        "booking": ["{n} мамырда 7 түн, екеуміз", "{n} шілдеде 10 түнге тур, үшеу", "{n} қыркүйекте тур керек, екі ересек"],
    },
    "en": {
        "avail": ["Do you have {n}?", "Is {n} available?", "Do you sell tours to {n}?"],
        "visa": ["Do I need a visa for {n}?", "Is a visa required for {n}?", "{n}: visa needed?"],
        "flight": ["How long is the flight to {n}?", "How many hours to fly to {n}?", "How long to fly to {n} from Astana?"],
        "season": ["When is the best time to go to {n}?", "{n}: which season is best?", "What is the best season for {n}?"],
        "desire": ["I want to go to {n}", "We are thinking about {n}", "tours to {n}"],
        "booking": ["{n} for 7 nights in May, two adults", "I want a tour to {n} for 10 nights in July for 3 people", "Tour to {n} in September, two adults"],
    },
}
PLACE_ASKS = ("flight", "visa", "season", "avail")

PLACES = [  # (country key, place (en, ru, kk), ask)
    ("Tanzania", ("Zanzibar", "Занзибар", "Занзибар"), "flight"), ("Uzbekistan", ("Samarkand", "Самарканд", "Самарқанд"), "desire"),
    ("Dominican Republic", ("Punta Cana", "Пунта-Кана", "Пунта-Кана"), "season"), ("India", ("Goa", "Гоа", "Гоа"), "avail"),
    ("Croatia", ("Dubrovnik", "Дубровник", "Дубровник"), "visa"), ("Morocco", ("Marrakech", "Марракеш", "Марракеш"), "season"),
    ("South Korea", ("Seoul", "Сеул", "Сеул"), "visa"), ("Japan", ("Osaka", "Осака", "Осака"), "flight"),
    ("Qatar", ("Doha", "Доха", "Доха"), "flight"), ("Kyrgyzstan", ("Issyk-Kul", "Иссык-Куль", "Ыстықкөл"), "season"),
    ("Bulgaria", ("Sunny Beach", "Солнечный берег", "Сани-Бич"), "avail"), ("Mexico", ("Cancun", "Канкун", "Канкун"), "season"),
]
CATALOG_Q = {"en": ["20 catalog where?", "catalog where", "20 countries where?"], "ru": ["20 каталог где?", "каталог где", "20 стран где"],
             "kk": ["20 бағыт қайда", "каталог қайда", "20 ел қайда"]}
PAIR_T = {
    "en": ["can you give me info from {a} to {b}?", "from {a} to {b}", "info {a} to {b}", "tell me about {a} and {b}", "give me information from {a} to {b} please",
           "details from {a} to {b}"],
    "ru": ["расскажи про {a} и {b}", "из {a} в {b}", "дай информацию из {a} в {b}", "подскажи по {a} и {b}", "информация про {a} и {b}", "справка по {a} и {b}"],
    "kk": ["{a} және {b} туралы айтып беріңіз", "{a} {b} туралы ақпарат", "{a} мен {b} жайлы айтыңыз", "{a} және {b} жайлы ақпарат бер"],
}
UNSAFE_Q = {"Afghanistan": ("Афганистан", "Ауғанстан", "Afghanistan"), "South Sudan": ("Южный Судан", "Оңтүстік Судан", "South Sudan"),
            "Iraq": ("Ирак", "Ирак", "Iraq"), "North Korea": ("Северная Корея", "Солтүстік Корея", "North Korea"), "Syria": ("Сирия", "Сирия", "Syria"),
            "Yemen": ("Йемен", "Йемен", "Yemen"), "Somalia": ("Сомали", "Сомали", "Somalia"), "Iran": ("Иран", "Иран", "Iran")}
UNSAFE_T = {"ru": ["Хочу тур в {n}", "{n} есть?", "Нужна ли виза в {n}?"], "kk": ["{n} бар ма?", "{n} бағытына тур бар ма?", "{n} виза керек пе?"],
            "en": ["I want a tour to {n}", "Do you have {n}?", "tours to {n}"]}


def _fmt(lang: str, ask: str, key: str, rng: random.Random) -> str:
    return rng.choice(TEMPLATES[lang][ask]).format(n=name_in(key, lang), to=name_to(key, lang))


def _ref(key: str, lang: str, ask: str, text: str, place: str = "") -> dict:
    return {"kind": "ref", "country": key, "ask": ask, "place": place}


def build(seed: int = SEED) -> list[dict]:
    rng = random.Random(seed)
    out: list[dict] = []

    def add(category: str, lang: str, turns: list[str], assertions: list[dict]) -> None:
        out.append({"id": f"a{len(out) + 1:03d}", "category": category, "lang": lang, "turns": turns, "assertions": assertions})

    # A: every one of the 64 countries once (ru 32 / kk 16 / en 16)
    langs_a = (["ru", "ru", "kk", "en"] * 16)
    order = KEYS[:]
    for i, key in enumerate(order):
        lang, ask = langs_a[i], ASKS[i % len(ASKS)]
        if lang == "kk" and ask == "booking" and i % 2:
            ask = "desire"
        t = _fmt(lang, ask, key, rng)
        add("01_country", lang, [t], [_ref(key, lang, ask, t)])
    # B: a second, different question about 23 of the countries (ru 12 / kk 6 / en 5)
    plan_b = ["ru"] * 12 + ["kk"] * 6 + ["en"] * 5
    picks = (KEYS[1::3] + KEYS[0::32])[:23]
    for i, (key, lang) in enumerate(zip(picks, plan_b)):
        ask = ASKS[(KEYS.index(key) + 2 + i) % len(ASKS)]
        t = _fmt(lang, ask, key, rng)
        add("02_second_question", lang, [t], [_ref(key, lang, ask, t)])
    # C: a place named instead of the country (ru 6 / kk 3 / en 1)
    plan_c = ["ru"] * 6 + ["kk"] * 3 + ["en"]
    for (key, place, ask), lang in zip(PLACES[:10], plan_c):
        pname = place[{"en": 0, "ru": 1, "kk": 2}[lang]]
        base = rng.choice(TEMPLATES[lang][ask])
        t = base.format(n=pname, to=pname)
        add("03_place", lang, [t], [{"kind": "ref", "country": key, "ask": ask, "place": pname}])
    # D: the telegraphic catalogue question (ru 3 / kk 3 / en 3)
    for lang in ("ru", "kk", "en"):
        for q in CATALOG_Q[lang]:
            add("04_catalog", lang, [q], [{"kind": "catalog"}])
    # E: info «from X to Y» — a reference country and a catalogue country (ru 10 / kk 5 / en 6)
    plan_e = ["en"] * 6 + ["ru"] * 10 + ["kk"] * 5
    shuffled = KEYS[:]
    rng.shuffle(shuffled)
    for i, lang in enumerate(plan_e):
        a = "Japan" if i == 0 else shuffled[i]
        b = "Italy" if i == 0 else rng.choice(CAT[:12])
        if lang == "ru":
            an, bn = (ADV[a].ru, CAT_RU[b]) if rng.random() < .5 else (acc_ru(ADV[a].ru), CAT_RU[b])
            t = rng.choice(PAIR_T["ru"]).format(a=an, b=bn)
        elif lang == "kk":
            t = rng.choice(PAIR_T["kk"]).format(a=ADV[a].kk, b=CAT_KK[b])
        else:
            t = (PAIR_T["en"][0] if i == 0 else rng.choice(PAIR_T["en"])).format(a=a.lower(), b=b.lower())
        add("05_from_to", lang, [t], [{"kind": "pair", "a": a, "b": b}])
    # F: closed / unsafe (ru 4 / kk 3 / en 2)
    unsafe_keys = list(UNSAFE_Q)
    for i, lang in enumerate(["ru"] * 4 + ["kk"] * 3 + ["en"] * 2):
        key = unsafe_keys[i % len(unsafe_keys)] if i > 1 else ("Afghanistan", "South Sudan")[i]
        nm = UNSAFE_Q[key][{"ru": 0, "kk": 1, "en": 2}[lang]]
        t = rng.choice(UNSAFE_T[lang]).format(n=nm)
        add("06_unsafe", lang, [t], [{"kind": "unsafe", "country": key}])
    # G: the guest leaves the reference country for a catalogue analogue and gets hotel cards (ru 8 / kk 4 / en 2)
    for i, lang in enumerate(["ru"] * 8 + ["kk"] * 4 + ["en"] * 2):
        key = KEYS[(i * 5 + 3) % len(KEYS)]
        an = ADV[key].analogs[0]
        t1 = _fmt(lang, "desire", key, rng)
        if lang == "ru":
            t2 = f"Давайте {CAT_RU.get(an, an)} на 7 ночей в мае, нас двое" if an in CAT_RU else f"Давайте {an} на 7 ночей в мае, нас двое"
        elif lang == "kk":
            t2 = f"{CAT_KK.get(an, an)} мамырда 7 түн, екеуміз"
        else:
            t2 = f"let's do {an} in May for 7 nights, two adults"
        add("07_leave_for_analogue", lang, [t1, t2], [_ref(key, lang, "desire", t1), {"kind": "book", "country": an}])
    return out


# ── the evaluator ────────────────────────────────────────────────────────────
def norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower().replace("ё", "е")).strip()


def _has_any(text: str, kws: list[str]) -> bool:
    return any(norm(k) in text for k in kws)


def _catalog_name(c: str, lang: str) -> str:
    return norm(msg.COUNTRY_NAMES[lang].get(c, c))


def check(a: dict, lang: str, reply: str, resp, state, turn_text: str = "") -> list[str]:
    t = norm(reply)
    turn_text = norm(turn_text)
    probs: list[str] = []
    ctx = state.context
    kind = a["kind"]
    if kind in ("ref", "pair", "unsafe") and (resp.slots.destination_country is not None or ctx.destination_country is not None):
        probs.append(f"destination saved: slot={resp.slots.destination_country!r} session={ctx.destination_country!r}")
    if kind in ("ref", "pair", "unsafe", "catalog"):
        if resp.results:
            probs.append(f"hotel cards shown ({len(resp.results)})")
        said = {c for c, forms in geo._CITY_FORMS.items() if any(re.search(r"(?<!\w)" + re.escape(f) + r"(?!\w)", turn_text) for f in forms)}
        for dep in (ctx.departure_city, resp.slots.departure_city):
            if dep is not None and dep not in said:
                probs.append(f"departure city invented: {dep!r}")
        if any(norm(m) in t for m in DEPARTURE_ERR):
            probs.append("«departures from …» error")
    if kind == "ref":
        adv = ADV[a["country"]]
        name = a.get("place") or name_in(adv.key, lang)
        if norm(name) not in t and norm(name_in(adv.key, lang)) not in t:
            probs.append(f"{name} not named")
        if not _has_any(t, HONEST[lang]):
            probs.append("no honest «no online calculation»")
        vkind = adv.visa.partition(":")[0]
        if not _has_any(t, VISA_KW[vkind][lang]):
            probs.append(f"visa class {adv.visa} not rendered")
        if adv.hours not in reply:
            probs.append(f"flight hours {adv.hours} missing")
        if a["ask"] in ("visa", "flight", "season"):
            first = LABELS[a["ask"]][lang]
            pos = {k: t.find(v[lang]) for k, v in LABELS.items()}
            if pos[a["ask"]] < 0 or any(0 <= p < pos[a["ask"]] for k, p in pos.items() if k != a["ask"]):
                probs.append(f"the asked fact «{first}» is not first")
        else:
            if any(t.find(v[lang]) < 0 for v in LABELS.values()):
                probs.append("a fact line (visa / flight / season) is missing")
        from agents import questions
        missing = [c for c in questions.analogs_of(a["country"]) if _catalog_name(c, lang) not in t]
        if missing:
            probs.append(f"analogues {missing} not offered")
        if "₸" not in reply:
            probs.append("no analogue price")
        if MANAGER[lang] not in t:
            probs.append("no manager offer")
    elif kind == "pair":
        a_adv = ADV[a["a"]]
        if norm(name_in(a["a"], lang)) not in t:
            probs.append(f"{a['a']} not named")
        if _catalog_name(a["b"], lang) not in t:
            probs.append(f"{a['b']} not named")
        vkind = a_adv.visa.partition(":")[0]
        if not _has_any(t, VISA_KW[vkind][lang]):
            probs.append("reference visa missing")
        if "₸" not in reply:
            probs.append("no catalogue price")
        if _has_any(t, STUB):
            probs.append("the generic recommendation stub")
    elif kind == "catalog":
        if "110" not in reply or "22" not in reply or "20" not in reply:
            probs.append("20 / 22 / 110 not in the overview")
        shown = [c for c in msg.COUNTRY_NAMES["en"] if c != "Europe" and _catalog_name(c, lang) in t]
        if len(shown) < 18:
            probs.append(f"only {len(shown)} catalogue countries listed")
        if _has_any(t, STUB):
            probs.append("the stub «you have not named a month»")
    elif kind == "unsafe":
        if REFUSAL[lang] not in t:
            probs.append("no polite refusal")
        if "₸" not in reply:
            probs.append("no safe analogue with a price")
        if _has_any(t, ["безвиз", "visa-free", "визасыз", "шенген", "best time", "лучшее время"]):
            probs.append("a reference was given for a closed direction")
    elif kind == "book":
        if resp.slots.destination_country != a["country"]:
            probs.append(f"destination {resp.slots.destination_country!r}, expected {a['country']}")
        if not resp.results or {c.country for c in resp.results} != {a["country"]}:
            probs.append("hotel cards of the analogue were not shown")
    return probs


def load(path: Path = DATA) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def evaluate(dialogs: list[dict], pipeline=None) -> tuple[list[dict], float]:
    from schemas import SessionState
    owned = None
    if pipeline is None:
        import train_eval_1000 as te
        owned = tempfile.TemporaryDirectory()
        client, pipeline = te.make_pipeline(owned.name)
    loop = asyncio.new_event_loop()
    fails: list[dict] = []
    t0 = time.perf_counter()
    for d in dialogs:
        state = SessionState()
        for i, text in enumerate(d["turns"]):
            try:
                resp, state = loop.run_until_complete(pipeline.handle(state, text, lang=d["lang"], today=TODAY))
            except Exception as exc:
                fails.append({"id": d["id"], "category": d["category"], "lang": d["lang"], "turn": i, "text": text, "problems": [f"exception {exc!r}"], "reply": ""})
                break
            probs = check(d["assertions"][i], d["lang"], resp.reply, resp, state, text)
            if probs:
                fails.append({"id": d["id"], "category": d["category"], "lang": d["lang"], "turn": i, "text": text, "problems": probs, "reply": resp.reply})
    elapsed = time.perf_counter() - t0
    loop.close()
    if owned is not None:
        owned.cleanup()
    return fails, elapsed


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true", help="rewrite tests/data/synthetic_150_advisory.jsonl")
    ap.add_argument("--data", help="evaluate an existing .jsonl instead of the generated dialogues")
    ap.add_argument("--show", type=int, default=0)
    args = ap.parse_args()
    dialogs = load(Path(args.data)) if args.data else build()
    if args.write:
        DATA.write_text("\n".join(json.dumps(d, ensure_ascii=False) for d in dialogs) + "\n", encoding="utf-8")
        print(f"wrote {len(dialogs)} dialogues to {DATA}")
    fails, elapsed = evaluate(dialogs)
    bad = {f["id"] for f in fails}
    from collections import Counter
    print(f"{len(dialogs) - len(bad)}/{len(dialogs)} dialogues pass ({100 * (len(dialogs) - len(bad)) / len(dialogs):.1f} %), "
          f"{sum(len(d['turns']) for d in dialogs)} turns in {elapsed:.2f} s; languages {dict(Counter(d['lang'] for d in dialogs))}")
    for f in fails[:args.show]:
        print(f"\n{f['id']} [{f['lang']}] {f['category']} t{f['turn']} {f['text']!r}\n  {f['problems']}\n  {f['reply'][:700]!r}")
    if fails and not args.show:
        print(Counter(p.split(":")[0][:40] for f in fails for p in f["problems"]).most_common(10))
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
