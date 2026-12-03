"""User-facing copy (RU / EN / KK) and seasonal prompt suggestions."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from schemas import SUPPORTED_COUNTRIES

COUNTRY_NAMES: dict[str, dict[str, str]] = {
    "ru": {"Turkey": "Турция", "Egypt": "Египет", "UAE": "ОАЭ", "Thailand": "Таиланд", "Maldives": "Мальдивы",
           "Vietnam": "Вьетнам", "Georgia": "Грузия", "Sri Lanka": "Шри-Ланка", "Indonesia": "Индонезия", "Spain": "Испания"},
    "en": {c: c for c in SUPPORTED_COUNTRIES},
    "kk": {"Turkey": "Түркия", "Egypt": "Мысыр", "UAE": "БАӘ", "Thailand": "Тайланд", "Maldives": "Мальдив",
           "Vietnam": "Вьетнам", "Georgia": "Грузия", "Sri Lanka": "Шри-Ланка", "Indonesia": "Индонезия", "Spain": "Испания"},
}
CITY_NAMES: dict[str, dict[str, str]] = {
    "ru": {"Astana": "Астана", "Almaty": "Алматы", "Shymkent": "Шымкент"},
    "en": {"Astana": "Astana", "Almaty": "Almaty", "Shymkent": "Shymkent"},
    "kk": {"Astana": "Астана", "Almaty": "Алматы", "Shymkent": "Шымкент"},
}

# Genitive forms for "вылет из ..." in Russian sentences.
CITY_FROM_RU = {"Astana": "Астаны", "Almaty": "Алматы", "Shymkent": "Шымкента"}

FIELD_LABELS: dict[str, dict[str, str]] = {
    "ru": {"destination_country": "направление", "check_in": "дату вылета", "nights": "количество ночей",
           "adults": "количество взрослых", "children_ages": "возраст каждого ребёнка", "budget_kzt": "бюджет"},
    "en": {"destination_country": "destination", "check_in": "departure date", "nights": "number of nights",
           "adults": "number of adults", "children_ages": "age of each child", "budget_kzt": "budget"},
    "kk": {"destination_country": "бағытты", "check_in": "ұшу күнін", "nights": "түн санын",
           "adults": "ересектер санын", "children_ages": "әр баланың жасын", "budget_kzt": "бюджетті"},
}

BADGE_WHY: dict[str, dict[str, str]] = {
    "ru": {"best_value": "самая выгодная цена среди подборки", "top_rated": "самый высокий рейтинг",
           "beachfront": "первая линия у моря", "family": "подходит для семей: есть детский клуб",
           "ultra_luxury": "премиальный уровень", "city_stay": "городской формат отдыха",
           "recommended": "лучшее сочетание рейтинга и цены"},
    "en": {"best_value": "the best price in this selection", "top_rated": "the highest guest rating",
           "beachfront": "beachfront location", "family": "family-friendly: kids club on site",
           "ultra_luxury": "premium tier", "city_stay": "city-stay format",
           "recommended": "the best balance of rating and price"},
    "kk": {"best_value": "таңдаудағы ең тиімді баға", "top_rated": "рейтингі ең жоғары",
           "beachfront": "теңіздің бірінші линиясы", "family": "отбасыларға ыңғайлы: балалар клубы бар",
           "ultra_luxury": "премиум деңгей", "city_stay": "қалалық демалыс форматы",
           "recommended": "рейтинг пен бағаның үйлесімі"},
}

T: dict[str, dict[str, str]] = {
    "ru": {
        "greeting": "Здравствуйте! Я ассистент Altolite AI. Расскажите, куда хотите поехать, на сколько ночей, с каким составом гостей и бюджетом — подберу пакетные туры.",
        "understood": "Принято:",
        "ask_missing": "Чтобы подобрать варианты, уточните, пожалуйста: {items}. Например: «Дубай, с 20 января на 7 ночей, 2 взрослых, бюджет 1,5 млн ₸».",
        "ask_children_ages": "Укажите, пожалуйста, возраст каждого ребёнка ({n}) — от этого зависят стоимость перелёта и размещения.",
        "ask_destination": "Какое направление рассмотрим? Доступно: {list}.",
        "unsupported_destination": "По направлению «{name}» у нас пока нет пакетных туров. Доступно: {list}.",
        "unsupported_departure": "Вылет из «{name}» пока недоступен. Доступные города вылета: Астана, Алматы, Шымкент.",
        "date_past": "Дата {date} уже прошла — укажите, пожалуйста, будущую дату вылета.",
        "date_too_far": "Дата {date} слишком далеко (поиск доступен на {days} дней вперёд). Укажите ближайшую дату.",
        "invalid_date": "Даты «{value}» не существует в календаре — проверьте, пожалуйста.",
        "invalid_nights": "Длительность поездки — от 1 до {max} ночей (вы указали {value}).",
        "invalid_adults": "В одной заявке может быть от 1 до {max} взрослых (вы указали {value}).",
        "invalid_children": "Количество детей — от 0 до {max} (вы указали {value}).",
        "invalid_children_age": "Возраст ребёнка должен быть от 0 до {max} лет.",
        "children_ages_mismatch": "Количество возрастов ({ages}) не совпадает с количеством детей ({children}).",
        "too_many_guests": "В одной заявке — не более {max} гостей; предыдущий состав группы сохранён.",
        "invalid_input": "Не удалось разобрать часть запроса — уже собранные параметры сохранены.",
        "invalid_generic": "Не удалось распознать значение поля «{field}».",
        "budget_mismatch": "На {nights} ночей в направлении «{country}» для {guests} гостей самый доступный пакет (перелёт + отель) начинается от {min} ₸ (~${usd}) — {hotel}. Ваш бюджет: {budget} ₸. Увеличьте бюджет, сократите срок или выберите другое направление.",
        "complete": "Подборка готова ({n}): {country}, {nights} ночей ({check_in} – {check_out}), {party}. Все они укладываются в бюджет {budget} ₸: полный пакет (перелёт + проживание + питание) стоит от {min} до {max} ₸. Главная рекомендация — {name} ({stars} зв., рейтинг {rating}) за {total} ₸: {why}.",
        "note_departure": "Вылет — из {city} (по умолчанию).",
        "note_meal": "Питание — базовое для каждого отеля; его можно изменить в карточке.",
        "note_relaxed": "Отелей {stars} зв. и выше в рамках бюджета меньше пяти, поэтому показаны и более простые варианты.",
        "disclaimer": "Индикативный расчёт пакетной стоимости: тариф актуализирует менеджер при подтверждении.",
        "error": "Сервис временно перегружен. Пожалуйста, повторите запрос через несколько секунд.",
        "passport_question": "Подскажите, у всех ли туристов есть действующие загранпаспорта со сроком действия не менее 6 месяцев после возвращения (до {date})?",
        "passport_yes": "Отлично, документы в порядке — можно оформлять заявку.",
        "passport_no": "Приняли: с паспортами нужна подготовка. Менеджер подскажет по срокам оформления; выбранный вариант можно зарезервировать заранее.",
    },
    "en": {
        "greeting": "Hello! I'm the Altolite AI assistant. Tell me where you'd like to go, for how many nights, with how many guests and what budget — I'll put together package options.",
        "understood": "Noted:",
        "ask_missing": "To find options, please tell me: {items}. For example: \"Dubai from Jan 20 for 7 nights, 2 adults, budget 1.5M KZT\".",
        "ask_children_ages": "Please tell me the age of each child ({n}) — flight and room pricing depends on it.",
        "ask_destination": "Which destination should we consider? Available: {list}.",
        "unsupported_destination": "We don't have package tours to \"{name}\" yet. Available: {list}.",
        "unsupported_departure": "Departures from \"{name}\" aren't available yet. Departure cities: Astana, Almaty, Shymkent.",
        "date_past": "{date} is in the past — please give a future departure date.",
        "date_too_far": "{date} is too far ahead (search covers {days} days). Please choose a nearer date.",
        "invalid_date": "The date \"{value}\" does not exist in the calendar — please check it.",
        "invalid_nights": "A stay must be 1 to {max} nights (you said {value}).",
        "invalid_adults": "One booking can have 1 to {max} adults (you said {value}).",
        "invalid_children": "The number of children must be 0 to {max} (you said {value}).",
        "invalid_children_age": "A child's age must be between 0 and {max}.",
        "children_ages_mismatch": "The number of ages ({ages}) does not match the number of children ({children}).",
        "too_many_guests": "One booking holds at most {max} guests; your previous party was kept.",
        "invalid_input": "Part of the request could not be understood — everything collected so far is kept.",
        "invalid_generic": "Could not recognise the value for \"{field}\".",
        "budget_mismatch": "For {nights} nights in {country} for {guests} guests the most affordable package (flight + hotel) starts at {min} KZT (~${usd}) — {hotel}. Your budget is {budget} KZT. Please raise the budget, shorten the stay or pick another destination.",
        "complete": "Your selection is ready ({n} options): {country}, {nights} nights ({check_in} – {check_out}), {party}. All fit your {budget} KZT budget: the full package (flight + stay + meals) costs {min} to {max} KZT. Top pick — {name} ({stars}-star, rated {rating}) at {total} KZT: {why}.",
        "note_departure": "Departure from {city} (default).",
        "note_meal": "Meals use each hotel's base plan; you can change it on the card.",
        "note_relaxed": "Fewer than five {stars}-star and higher hotels fit the budget, so simpler options are included too.",
        "disclaimer": "Indicative package pricing: a manager confirms the final tariff at booking.",
        "error": "The service is busy right now. Please try again in a few seconds.",
        "passport_question": "Does every traveller hold a valid passport that stays valid for at least 6 months after the return date (until {date})?",
        "passport_yes": "Great, the documents are in order — you can submit a request.",
        "passport_no": "Noted: the passports need some preparation. A manager will advise on renewal timing; the selected option can still be reserved in advance.",
    },
    "kk": {
        "greeting": "Сәлеметсіз бе! Мен Altolite AI көмекшісімін. Қай бағытқа, қанша түнге, қанша қонақпен және қандай бюджетпен барғыңыз келетінін айтыңыз — пакеттік турларды таңдаймын.",
        "understood": "Қабылданды:",
        "ask_missing": "Нұсқаларды таңдау үшін нақтылаңыз: {items}. Мысалы: «Дубай, 20 қаңтардан 7 түнге, 2 ересек, бюджет 1,5 млн ₸».",
        "ask_children_ages": "Әр баланың жасын көрсетіңіз ({n}) — ұшақ пен орналасу бағасы соған байланысты.",
        "ask_destination": "Қай бағытты қарастырамыз? Қолжетімді: {list}.",
        "unsupported_destination": "«{name}» бағыты бойынша пакеттік турлар әзірге жоқ. Қолжетімді: {list}.",
        "unsupported_departure": "«{name}» қаласынан ұшу әзірге қолжетімсіз. Ұшу қалалары: Астана, Алматы, Шымкент.",
        "date_past": "{date} күні өтіп кетті — болашақ ұшу күнін көрсетіңіз.",
        "date_too_far": "{date} күні тым алыс (іздеу {days} күнге дейін). Жақынырақ күнді таңдаңыз.",
        "invalid_date": "«{value}» күні күнтізбеде жоқ — тексеріп көріңіз.",
        "invalid_nights": "Сапар ұзақтығы — 1-ден {max} түнге дейін (сіз {value} көрсеттіңіз).",
        "invalid_adults": "Бір өтінімде 1-ден {max} ересекке дейін болады (сіз {value} көрсеттіңіз).",
        "invalid_children": "Балалар саны — 0-ден {max}-ға дейін (сіз {value} көрсеттіңіз).",
        "invalid_children_age": "Баланың жасы 0-ден {max}-ға дейін болуы керек.",
        "children_ages_mismatch": "Жас саны ({ages}) балалар санына ({children}) сәйкес келмейді.",
        "too_many_guests": "Бір өтінімде ең көбі {max} қонақ; алдыңғы құрам сақталды.",
        "invalid_input": "Сұраныстың бір бөлігі түсініксіз болды — жиналған параметрлер сақталды.",
        "invalid_generic": "«{field}» өрісінің мәнін тану мүмкін болмады.",
        "budget_mismatch": "«{country}» бағытына {nights} түнге {guests} қонаққа ең қолжетімді пакет (ұшақ + қонақ үй) {min} ₸ (~${usd}) бастап — {hotel}. Сіздің бюджет: {budget} ₸. Бюджетті арттырыңыз, түн санын азайтыңыз немесе басқа бағыт таңдаңыз.",
        "complete": "Таңдау дайын ({n} нұсқа): {country}, {nights} түн ({check_in} – {check_out}), {party}. Барлығы {budget} ₸ бюджетке сыяды: толық пакет (ұшақ + тұру + тамақ) {min} – {max} ₸. Басты ұсыныс — {name} ({stars} жұлдыз, рейтинг {rating}), {total} ₸: {why}.",
        "note_departure": "Ұшу қаласы — {city} (әдепкі).",
        "note_meal": "Тамақтану — әр қонақ үйдің базалық тарифі; карточкада өзгертуге болады.",
        "note_relaxed": "Бюджетке сыятын {stars} жұлдыз және одан жоғары қонақ үйлер бестен аз, сондықтан қарапайым нұсқалар да көрсетілді.",
        "disclaimer": "Бұл — индикативті есеп: тарифті брондау кезінде менеджер нақтылайды.",
        "error": "Сервис қазір бос емес. Бірнеше секундтан кейін қайталап көріңіз.",
        "passport_question": "Барлық туристерде қайту күнінен кейін кемінде 6 ай жарамды шетелдік төлқұжат бар ма ({date} дейін)?",
        "passport_yes": "Тамаша, құжаттар дұрыс — өтінім қалдыруға болады.",
        "passport_no": "Түсінікті: төлқұжаттарды дайындау қажет. Менеджер рәсімдеу мерзімін айтады; таңдалған нұсқаны алдын ала брондауға болады.",
    },
}

_MONTHS = {
    "ru": ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября", "декабря"],
    "en": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
    "kk": ["қаңтар", "ақпан", "наурыз", "сәуір", "мамыр", "маусым", "шілде", "тамыз", "қыркүйек", "қазан", "қараша", "желтоқсан"],
}


def money(value: int) -> str:
    return f"{value:,}".replace(",", " ")


def party(lang: str, adults: int, children: int) -> str:
    if lang == "ru":
        return f"взрослых: {adults}" + (f", детей: {children}" if children else "")
    if lang == "kk":
        return f"ересек: {adults}" + (f", бала: {children}" if children else "")
    text = f"{adults} adult{'s' if adults != 1 else ''}"
    return text + (f", {children} child{'ren' if children != 1 else ''}" if children else "")


def passport_question(lang: str, until: date) -> str:
    return T[lang]["passport_question"].format(date=until.strftime("%d.%m.%Y"))


def render(lang: str, key: str, **params: Any) -> str:
    return T[lang][key].format(**params)


def date_label(lang: str, d: date) -> str:
    month = _MONTHS[lang][d.month - 1]
    return f"{month} {d.day}" if lang == "en" else f"{d.day} {month}"


def country_list(lang: str) -> str:
    return ", ".join(COUNTRY_NAMES[lang][c] for c in SUPPORTED_COUNTRIES)


def seasonal_prompts(lang: str, today: date) -> list[str]:
    """Quick-start suggestions that always point to upcoming dates."""
    d1, d2, d3, d4 = (today + timedelta(days=n) for n in (35, 70, 105, 140))
    L = lambda d: date_label(lang, d)  # noqa: E731
    if lang == "ru":
        return [
            f"Соло-поездка в Дубай из Астаны с {L(d1)} на 5 ночей, бюджет $2 500",
            f"Семейный отдых в Анталье из Астаны с {L(d2)} на 7 ночей: 2 взрослых, 1 ребёнок (6 лет), бюджет $3 500",
            f"Отдых на Пхукете из Алматы с {L(d3)} на 8 ночей: 2 взрослых, бюджет 2 500 000 ₸",
            f"Мальдивы из Алматы с {L(d4)} на 7 ночей, 2 взрослых, всё включено, бюджет $7 000",
        ]
    if lang == "kk":
        return [
            f"Астанадан Дубайға {L(d1)} бастап 5 түнге, 1 ересек, бюджет $2 500",
            f"Астанадан Анталияға {L(d2)} бастап 7 түнге: 2 ересек, 1 бала (6 жас), бюджет $3 500",
            f"Алматыдан Пхукетке {L(d3)} бастап 8 түнге: 2 ересек, бюджет 2 500 000 ₸",
            f"Алматыдан Мальдивке {L(d4)} бастап 7 түнге, 2 ересек, бюджет $7 000",
        ]
    return [
        f"Solo trip to Dubai from Astana departing {L(d1)} for 5 nights, 1 adult, $2,500 budget",
        f"Family holiday in Antalya from Astana departing {L(d2)} for 7 nights: 2 adults, 1 child (age 6), $3,500 budget",
        f"Phuket vacation from Almaty departing {L(d3)} for 8 nights: 2 adults, 2,500,000 KZT budget",
        f"Maldives from Almaty departing {L(d4)} for 7 nights, 2 adults, all inclusive, $7,000 budget",
    ]
