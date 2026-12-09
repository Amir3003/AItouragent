"""User-facing copy (RU / EN / KK) and seasonal prompt suggestions."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from schemas import SUPPORTED_COUNTRIES

COUNTRY_NAMES: dict[str, dict[str, str]] = {
    "ru": {"Turkey": "Турция", "Egypt": "Египет", "UAE": "ОАЭ", "Thailand": "Таиланд", "Maldives": "Мальдивы",
           "Vietnam": "Вьетнам", "Georgia": "Грузия", "Sri Lanka": "Шри-Ланка", "Indonesia": "Индонезия", "Spain": "Испания",
           "Argentina": "Аргентина", "Italy": "Италия", "France": "Франция", "Greece": "Греция", "Czechia": "Чехия",
           "Hungary": "Венгрия", "Cyprus": "Кипр", "Germany": "Германия", "Austria": "Австрия", "Montenegro": "Черногория", "Europe": "Европа"},
    "en": {**{c: c for c in SUPPORTED_COUNTRIES}, "Europe": "Europe"},
    "kk": {"Turkey": "Түркия", "Egypt": "Мысыр", "UAE": "БАӘ", "Thailand": "Тайланд", "Maldives": "Мальдив",
           "Vietnam": "Вьетнам", "Georgia": "Грузия", "Sri Lanka": "Шри-Ланка", "Indonesia": "Индонезия", "Spain": "Испания",
           "Argentina": "Аргентина", "Italy": "Италия", "France": "Франция", "Greece": "Грекия", "Czechia": "Чехия",
           "Hungary": "Венгрия", "Cyprus": "Кипр", "Germany": "Германия", "Austria": "Австрия", "Montenegro": "Черногория", "Europe": "Еуропа"},
}
CITY_NAMES: dict[str, dict[str, str]] = {
    "ru": {"Astana": "Астана", "Almaty": "Алматы", "Shymkent": "Шымкент", "Aktau": "Актау", "Aktobe": "Актобе",
           "Karaganda": "Караганда"},
    "en": {"Astana": "Astana", "Almaty": "Almaty", "Shymkent": "Shymkent", "Aktau": "Aktau", "Aktobe": "Aktobe",
           "Karaganda": "Karaganda"},
    "kk": {"Astana": "Астана", "Almaty": "Алматы", "Shymkent": "Шымкент", "Aktau": "Ақтау", "Aktobe": "Ақтөбе",
           "Karaganda": "Қарағанды"},
}

# Genitive forms for "вылет из ..." in Russian sentences.
CITY_FROM_RU = {"Astana": "Астаны", "Almaty": "Алматы", "Shymkent": "Шымкента", "Aktau": "Актау", "Aktobe": "Актобе",
                "Karaganda": "Караганды"}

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
        "greeting": "Здравствуйте! Я ассистент Lanvek AI. Расскажите, куда хотите поехать, на сколько ночей, с каким составом гостей и бюджетом — подберу пакетные туры.",
        "ack": "Пожалуйста! Если появятся вопросы — пишите. А чтобы подобрать тур, расскажите, куда хотите поехать, на сколько ночей, с кем и с каким бюджетом.",
        "greeting_smalltalk": "Здравствуйте! Спасибо, всё хорошо — с радостью помогу. Я ассистент Lanvek AI. Расскажите, куда хотите поехать, на сколько ночей, с каким составом гостей и бюджетом — подберу пакетные туры.",
        "understood": "Принято:",
        "ask_missing": "Чтобы подобрать варианты, уточните, пожалуйста: {items}. Например: «Дубай, с 20 января на 7 ночей, 2 взрослых, бюджет 1,5 млн ₸».",
        "ask_children_ages": "Укажите, пожалуйста, возраст каждого ребёнка ({n}) — от этого зависят стоимость перелёта и размещения.",
        "ask_destination": "Какое направление рассмотрим? Доступно: {list}.",
        "unsupported_destination": f"К сожалению, направления «{{name}}» в онлайн-каталоге пока нет: сейчас в нём {len(SUPPORTED_COUNTRIES)} популярных направлений (стран) — {{list}}. Что могу предложить: 1) передать запрос менеджеру агентства для индивидуального расчёта; 2) показать лучшие похожие варианты из доступных стран под ваш бюджет и сезон. Скажите, как вам удобнее.",
        "unsupported_departure": "Вылет из «{name}» пока недоступен. Доступные города вылета: Астана, Алматы, Шымкент, Актау, Актобе, Караганда.",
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
        "complete_head": "Подборка готова — нашли {options} в рамках бюджета до {budget} ₸:",
        "complete_head_range": "Подборка готова — нашли {options} в вашей вилке бюджета {budget} ₸ (сначала те, что попадают в диапазон):",
        "complete_head_open": "Подборка готова. Бюджет вы не называли, поэтому показываю варианты в разных ценовых сегментах:",
        "segment_optimal": "Оптимальный",
        "segment_comfort": "Комфорт",
        "segment_premium": "Премиум",
        "star_short": " зв.",
        "open_budget_offer": "Назовите комфортный бюджет — сузим подборку и подскажу, что можно улучшить в рамках суммы.",
        "complete_destination": "Направление: {country} ({departure})",
        "complete_dates": "Даты и длительность: {check_in} – {check_out} ({nights})",
        "complete_party": "Состав: {party}",
        "complete_meal": "Питание: {meal}",
        "complete_meal_base": "Питание: базовое для каждого отеля (его можно изменить в карточке)",
        "passport_label": "Проверка паспортов",
        "complete_price": "Стоимость полного пакета: от {min} до {max} ₸ (перелёт + отель + питание)",
        "complete_price_single": "Стоимость полного пакета: {min} ₸ (перелёт + отель + питание)",
        "complete_top": "Главная рекомендация: {name} ({stars} зв., рейтинг {rating}) — {total} ₸",
        "note_departure": "Вылет — из {city} (по умолчанию).",
        "note_meal": "Питание — базовое для каждого отеля; его можно изменить в карточке.",
        "note_relaxed": "Отелей {stars} зв. и выше в рамках бюджета меньше пяти, поэтому показаны и более простые варианты.",
        "disclaimer": "Индикативный расчёт пакетной стоимости: тариф актуализирует менеджер при подтверждении.",
        "error": "Сервис временно перегружен. Пожалуйста, повторите запрос через несколько секунд.",
        "passport_hint": "Для вылета загранпаспорта должны действовать не менее 6 месяцев после возвращения (до {date}) — статус паспортов можно отметить в заявке.",
        "closing_invite": "Выберите подходящий отель ниже и нажмите «Оставить заявку» — все ваши уточнения из чата я подставлю в заявку.",
        "passport_yes": "Отлично, документы в порядке — можно оформлять заявку.",
        "passport_no": "Приняли: с паспортами нужна подготовка. Менеджер подскажет по срокам оформления; выбранный вариант можно зарезервировать заранее.",
    },
    "en": {
        "greeting": "Hello! I'm the Lanvek AI assistant. Tell me where you'd like to go, for how many nights, with how many guests and what budget — I'll put together package options.",
        "ack": "You're welcome! If you have more questions, just ask. And to put a tour together, tell me where you'd like to go, for how many nights, with whom and on what budget.",
        "greeting_smalltalk": "Hello! I'm doing well, thank you for asking. I'm the Lanvek AI assistant. Tell me where you'd like to go, for how many nights, with how many guests and what budget — I'll put together package options.",
        "understood": "Noted:",
        "ask_missing": "To find options, please tell me: {items}. For example: \"Dubai from Jan 20 for 7 nights, 2 adults, budget 1.5M KZT\".",
        "ask_children_ages": "Please tell me the age of each child ({n}) — flight and room pricing depends on it.",
        "ask_destination": "Which destination should we consider? Available: {list}.",
        "unsupported_destination": f"Unfortunately \"{{name}}\" is not in our online catalogue yet: it currently covers {len(SUPPORTED_COUNTRIES)} popular destinations (countries) — {{list}}. Here is what I can do: 1) pass your request to an agency manager for an individual quote; 2) show the best similar options from the available countries for your budget and season. Tell me which you prefer.",
        "unsupported_departure": "Departures from \"{name}\" aren't available yet. Departure cities: Astana, Almaty, Shymkent, Aktau, Aktobe, Karaganda.",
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
        "complete_head": "Your selection is ready — found {options} within your budget of up to {budget} KZT:",
        "complete_head_range": "Your selection is ready — found {options} within your budget corridor of {budget} KZT (those inside the range come first):",
        "complete_head_open": "Your selection is ready. You did not mention a budget, so here are options across price segments:",
        "segment_optimal": "Best value",
        "segment_comfort": "Comfort",
        "segment_premium": "Premium",
        "star_short": "-star",
        "open_budget_offer": "Tell me a comfortable budget and I will narrow the selection and show what can be improved within it.",
        "complete_destination": "Destination: {country} ({departure})",
        "complete_dates": "Dates and length: {check_in} – {check_out} ({nights})",
        "complete_party": "Party: {party}",
        "complete_meal": "Meals: {meal}",
        "complete_meal_base": "Meals: each hotel's base plan (you can change it on the card)",
        "passport_label": "Passport check",
        "complete_price": "Full package price: {min} to {max} KZT (flight + hotel + meals)",
        "complete_price_single": "Full package price: {min} KZT (flight + hotel + meals)",
        "complete_top": "Top pick: {name} ({stars}-star, rated {rating}) — {total} KZT",
        "note_departure": "Departure from {city} (default).",
        "note_meal": "Meals use each hotel's base plan; you can change it on the card.",
        "note_relaxed": "Fewer than five {stars}-star and higher hotels fit the budget, so simpler options are included too.",
        "disclaimer": "Indicative package pricing: a manager confirms the final tariff at booking.",
        "error": "The service is busy right now. Please try again in a few seconds.",
        "passport_hint": "Passports must stay valid for at least 6 months after the return date (until {date}); you can mark their status in the request.",
        "closing_invite": "Pick the hotel you like below and press “Request booking” — I will carry everything you told me here into the request.",
        "passport_yes": "Great, the documents are in order — you can submit a request.",
        "passport_no": "Noted: the passports need some preparation. A manager will advise on renewal timing; the selected option can still be reserved in advance.",
    },
    "kk": {
        "greeting": "Сәлеметсіз бе! Мен Lanvek AI көмекшісімін. Қай бағытқа, қанша түнге, қанша қонақпен және қандай бюджетпен барғыңыз келетінін айтыңыз — пакеттік турларды таңдаймын.",
        "ack": "Оқасы жоқ! Сұрақ туындаса — жазыңыз. Ал тур таңдау үшін қайда, қанша түнге, кіммен және қандай бюджетпен барғыңыз келетінін айтыңыз.",
        "greeting_smalltalk": "Сәлеметсіз бе! Рахмет, жақсы — көмектесуге қуаныштымын. Мен Lanvek AI көмекшісімін. Қай бағытқа, қанша түнге, қанша қонақпен және қандай бюджетпен барғыңыз келетінін айтыңыз — пакеттік турларды таңдаймын.",
        "understood": "Қабылданды:",
        "ask_missing": "Нұсқаларды таңдау үшін нақтылаңыз: {items}. Мысалы: «Дубай, 20 қаңтардан 7 түнге, 2 ересек, бюджет 1,5 млн ₸».",
        "ask_children_ages": "Әр баланың жасын көрсетіңіз ({n}) — ұшақ пен орналасу бағасы соған байланысты.",
        "ask_destination": "Қай бағытты қарастырамыз? Қолжетімді: {list}.",
        "unsupported_destination": f"Өкінішке қарай, «{{name}}» бағыты онлайн-каталогта әзірге жоқ: қазір онда {len(SUPPORTED_COUNTRIES)} танымал бағыт (ел) бар — {{list}}. Мен мынаны ұсына аламын: 1) сұранысты агенттік менеджеріне жеке есептеу үшін беру; 2) бюджетіңіз бен маусымыңызға сай қолжетімді елдерден ең жақсы ұқсас нұсқаларды көрсету. Қайсысы ыңғайлы екенін айтыңыз.",
        "unsupported_departure": "«{name}» қаласынан ұшу әзірге қолжетімсіз. Ұшу қалалары: Астана, Алматы, Шымкент, Ақтау, Ақтөбе, Қарағанды.",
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
        "complete_head": "Таңдау дайын — {budget} ₸-ге дейінгі бюджетке сыятын {options} таптық:",
        "complete_head_range": "Таңдау дайын — {budget} ₸ бюджет аралығына сыятын {options} таптық (аралыққа түсетіндері бірінші):",
        "complete_head_open": "Таңдау дайын. Бюджетті көрсетпегендіктен, әртүрлі баға сегменттеріндегі нұсқаларды ұсынамын:",
        "segment_optimal": "Тиімді",
        "segment_comfort": "Комфорт",
        "segment_premium": "Премиум",
        "star_short": " жұлдыз",
        "open_budget_offer": "Ыңғайлы бюджетті айтыңыз — таңдауды тарылтып, сома ішінде нені жақсартуға болатынын айтамын.",
        "complete_destination": "Бағыт: {country} ({departure})",
        "complete_dates": "Күндері мен ұзақтығы: {check_in} – {check_out} ({nights})",
        "complete_party": "Құрамы: {party}",
        "complete_meal": "Тамақтану: {meal}",
        "complete_meal_base": "Тамақтану: әр қонақ үйдің базалық тарифі (карточкада өзгертуге болады)",
        "passport_label": "Төлқұжатты тексеру",
        "complete_price": "Толық пакет құны: {min} – {max} ₸ (ұшақ + қонақ үй + тамақ)",
        "complete_price_single": "Толық пакет құны: {min} ₸ (ұшақ + қонақ үй + тамақ)",
        "complete_top": "Басты ұсыныс: {name} ({stars} жұлдыз, рейтинг {rating}) — {total} ₸",
        "note_departure": "Ұшу қаласы — {city} (әдепкі).",
        "note_meal": "Тамақтану — әр қонақ үйдің базалық тарифі; карточкада өзгертуге болады.",
        "note_relaxed": "Бюджетке сыятын {stars} жұлдыз және одан жоғары қонақ үйлер бестен аз, сондықтан қарапайым нұсқалар да көрсетілді.",
        "disclaimer": "Бұл — индикативті есеп: тарифті брондау кезінде менеджер нақтылайды.",
        "error": "Сервис қазір бос емес. Бірнеше секундтан кейін қайталап көріңіз.",
        "passport_hint": "Шетелдік төлқұжат қайту күнінен кейін кемінде 6 ай жарамды болуы керек ({date} дейін) — төлқұжат мәртебесін өтінімде белгілеуге болады.",
        "closing_invite": "Төмендегі ұнаған қонақүйді таңдап, «Өтінім қалдыру» батырмасын басыңыз — чатта айтқандарыңыздың бәрін өтінімге қосамын.",
        "passport_yes": "Тамаша, құжаттар дұрыс — өтінім қалдыруға болады.",
        "passport_no": "Түсінікті: төлқұжаттарды дайындау қажет. Менеджер рәсімдеу мерзімін айтады; таңдалған нұсқаны алдын ала брондауға болады.",
    },
}

_MONTHS = {
    "ru": ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября", "декабря"],
    "en": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
    "kk": ["қаңтар", "ақпан", "наурыз", "сәуір", "мамыр", "маусым", "шілде", "тамыз", "қыркүйек", "қазан", "қараша", "желтоқсан"],
}


_KK_LETTERS = set("әғқңөұүһӘҒҚҢӨҰҮҺ")


def effective_lang(lang: str, message: str) -> str:
    """A Russian-interface guest who writes in Kazakh (two or more Kazakh-only letters) gets a Kazakh answer.

    English stays English (an explicit UI choice) and an explicit "kk" never changes."""
    if lang == "ru" and sum(1 for ch in message if ch in _KK_LETTERS) >= 2:
        return "kk"
    return lang


def money(value: int) -> str:
    """Thousands separated by a non-breaking space, so a sum never wraps in the middle of a number."""
    return f"{value:,}".replace(",", "\u00a0")


def party(lang: str, adults: int, children: int) -> str:
    if lang == "ru":
        return f"взрослых: {adults}" + (f", детей: {children}" if children else "")
    if lang == "kk":
        return f"ересек: {adults}" + (f", бала: {children}" if children else "")
    text = f"{adults} adult{'s' if adults != 1 else ''}"
    return text + (f", {children} child{'ren' if children != 1 else ''}" if children else "")


def _plural_ru(n: int, one: str, few: str, many: str) -> str:
    if n % 10 == 1 and n % 100 != 11:
        return one
    if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        return few
    return many


def options_label(lang: str, n: int) -> str:
    if lang == "ru":
        return f"{n} {_plural_ru(n, 'вариант', 'варианта', 'вариантов')}"
    if lang == "kk":
        return f"{n} нұсқа"
    return f"{n} option{'s' if n != 1 else ''}"


def nights_label(lang: str, n: int) -> str:
    if lang == "ru":
        return f"{n} {_plural_ru(n, 'ночь', 'ночи', 'ночей')}"
    if lang == "kk":
        return f"{n} түн"
    return f"{n} night{'s' if n != 1 else ''}"


def party_line(lang: str, adults: int, children: int) -> str:
    """Natural-language party for the structured reply: '2 взрослых, 1 ребёнок'."""
    if lang == "ru":
        text = f"{adults} {_plural_ru(adults, 'взрослый', 'взрослых', 'взрослых')}"
        return text + (f", {children} {_plural_ru(children, 'ребёнок', 'ребёнка', 'детей')}" if children else "")
    if lang == "kk":
        return f"{adults} ересек" + (f", {children} бала" if children else "")
    text = f"{adults} adult{'s' if adults != 1 else ''}"
    return text + (f", {children} child{'ren' if children != 1 else ''}" if children else "")


def departure_label(lang: str, city: str) -> str:
    if lang == "ru":
        return f"вылет из {CITY_FROM_RU[city]}"
    if lang == "kk":
        return f"ұшу қаласы: {CITY_NAMES['kk'][city]}"
    return f"departing from {CITY_NAMES['en'][city]}"


MEAL_NAMES: dict[str, dict[str, str]] = {
    "ru": {"RO": "без питания", "BB": "завтраки", "HB": "полупансион", "FB": "полный пансион", "AI": "всё включено", "UAI": "ультра всё включено"},
    "en": {"RO": "room only", "BB": "bed & breakfast", "HB": "half board", "FB": "full board", "AI": "all inclusive", "UAI": "ultra all inclusive"},
    "kk": {"RO": "тамақсыз", "BB": "таңғы ас", "HB": "жартылай пансион", "FB": "толық пансион", "AI": "бәрі қосылған", "UAI": "ультра бәрі қосылған"},
}


def meal_line(lang: str, plan: str | None) -> str:
    """The 'Meals' bullet of the structured reply: the guest's plan, or the hotel's base plan when none was asked for."""
    if plan and plan in MEAL_NAMES[lang]:
        return T[lang]["complete_meal"].format(meal=MEAL_NAMES[lang][plan])
    return T[lang]["complete_meal_base"]


def passport_hint(lang: str, until: date) -> str:
    return T[lang]["passport_hint"].format(date=until.strftime("%d.%m.%Y"))


def render(lang: str, key: str, **params: Any) -> str:
    return T[lang][key].format(**params)


def date_label(lang: str, d: date) -> str:
    month = _MONTHS[lang][d.month - 1]
    return f"{month} {d.day}" if lang == "en" else f"{d.day} {month}"


def country_list(lang: str) -> str:
    return ", ".join(COUNTRY_NAMES[lang][c] for c in SUPPORTED_COUNTRIES)


EXAMPLE_PROMPTS: dict[str, list[str]] = {
    "ru": [
        "Сбежать к тёплому морю в мае без визы, вдвоём из Алматы до 1,8 млн ₸",
        "Мальдивы или Бали для романтики вдвоём — что лучше выбрать?",
        "Италия на неделю в августе: море, красивая архитектура и вкусная еда",
        "Семейный отпуск в Турцию в июне с ребёнком 5 лет, All Inclusive",
        "Хочу на Фукуок в ноябре на 10 ночей из Астаны, спокойный пляж",
    ],
    "kk": [
        "Мамырда визасыз жылы теңізге екеуміз ұшқымыз келеді, бюджет 1,8 млн ₸",
        "Мальдив немесе Бали — бал айына қайсысы жақсы?",
        "Тамызда Италияға 7 түнге: теңіз бен әдемі қалаларды аралау",
        "Маусымда 5 жасар баламен Түркияға All Inclusive демалыс",
        "Қарашада Астанадан Фукуокқа 10 түнге тыныш жағажайға тур",
    ],
    "en": [
        "Warm visa-free beach escape in May for two from Almaty, under $3,500",
        "Maldives or Bali for a honeymoon — which resort fits better?",
        "A week in Italy in August: sunny coast, great food and history",
        "Family getaway to Turkey in June with a 5-year-old, All Inclusive",
        "10 nights in Phu Quoc in November from Astana, quiet beach vibe",
    ],
}


def seasonal_prompts(lang: str, today: date) -> list[str]:
    """Clickable example requests: atmospheric scenarios (mood, visa-free, resort comparison, family AI, Europe)."""
    return list(EXAMPLE_PROMPTS.get(lang, EXAMPLE_PROMPTS["en"]))
