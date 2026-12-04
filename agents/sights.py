"""Landmarks and things to do per destination country, in the three UI languages.

The consultant answers "what is there to see in Vietnam?" from this table only, so every line stays inside the asked
country (no neighbours, no invented places). Each entry is (name, note); the three languages have the same entries in the same
order (checked by `tests/test_consultant_questions.py`). Resorts without automatic pricing are said so in the closing line.
"""

from __future__ import annotations

SIGHTS: dict[str, dict[str, list[tuple[str, str]]]] = {
    "Vietnam": {
        "ru": [
            ("Дананг, Золотой мост", "пешеходный мост на горе Ба На с огромными каменными ладонями — знаменитая «Рука Бога»; рядом французская деревня и канатная дорога"),
            ("Дананг, Мраморные горы и пляж Миакхе", "пещеры, пагоды и смотровые площадки, а затем длинный городской пляж"),
            ("Хойан", "старый торговый город с жёлтыми домами и фонариками примерно в 30 км от Дананга"),
            ("Хюэ", "бывшая императорская столица: цитадель и гробницы, поездка через живописный перевал Хайван"),
            ("Фукуок", "остров с белыми пляжами Сао и Бай Кем, парком VinWonders и канатной дорогой над морем"),
            ("Нячанг", "курорт с островными экскурсиями, грязевыми ваннами и башнями По Нагар"),
        ],
        "en": [
            ("Da Nang, the Golden Bridge", "a footbridge on Ba Na Hills held up by giant stone hands — the famous \"Hand of God\"; a French-style village and a cable car are nearby"),
            ("Da Nang, Marble Mountains and My Khe beach", "caves, pagodas and viewpoints, then a long city beach"),
            ("Hoi An", "an old trading town of yellow houses and lanterns about 30 km from Da Nang"),
            ("Hue", "the former imperial capital: the citadel and royal tombs, reached over the scenic Hai Van Pass"),
            ("Phu Quoc", "an island with the white Sao and Bai Kem beaches, VinWonders park and a cable car over the sea"),
            ("Nha Trang", "a resort for island boat trips, mud baths and the Po Nagar towers"),
        ],
        "kk": [
            ("Дананг, Алтын көпір", "Ба На тауындағы алып тас алақандар ұстап тұрған жаяу жүргіншілер көпірі — әйгілі «Құдайдың қолы»; жанында француз үлгісіндегі ауыл мен аспалы жол бар"),
            ("Дананг, Мәрмәр таулар мен Миакхе жағажайы", "үңгірлер, пагодалар және шолу алаңдары, содан кейін ұзын қалалық жағажай"),
            ("Хойан", "Дананнан шамамен 30 км жердегі сары үйлер мен шамдарға толы көне сауда қаласы"),
            ("Хюэ", "бұрынғы императорлық астана: қамал мен патша кесенелері, жол Хайван асуы арқылы өтеді"),
            ("Фукуок", "аппақ Сао және Бай Кем жағажайлары, VinWonders саябағы және теңіз үстіндегі аспалы жолы бар арал"),
            ("Нячанг", "арал экскурсиялары, балшық ванналары және По Нагар мұнаралары бар курорт"),
        ],
        "tail": {
            "ru": "Автоматический расчёт сейчас доступен для Дананга; по Фукуоку и Нячангу менеджер подберёт отели и посчитает вручную.",
            "en": "Automatic pricing is available for Da Nang; for Phu Quoc and Nha Trang a manager will pick and price hotels by hand.",
            "kk": "Қазір автоматты есептеу Дананг бойынша бар; Фукуок пен Нячангты менеджер қолмен таңдап, есептейді.",
        },
    },
    "Turkey": {
        "ru": [
            ("Калеичи в Анталье", "старый город с римской гаванью и узкими улицами"),
            ("Водопады Дюден", "водопады рядом с Антальей, где река падает прямо в море"),
            ("Аспендос и Перге", "римский театр, который до сих пор действует, и руины античного города"),
            ("Каньон Кёпрюлю", "рафтинг и джиппинг в национальном парке"),
            ("Памуккале", "белые известковые террасы и Иераполис; поездка на целый день"),
        ],
        "en": [
            ("Kaleici in Antalya", "the old town with a Roman harbour and narrow lanes"),
            ("Duden waterfalls", "waterfalls near Antalya where the river drops straight into the sea"),
            ("Aspendos and Perge", "a Roman theatre that is still in use and the ruins of an ancient city"),
            ("Koprulu Canyon", "rafting and jeep trips in a national park"),
            ("Pamukkale", "white travertine terraces and Hierapolis; a full-day trip"),
        ],
        "kk": [
            ("Анталиядағы Калеичи", "рим айлағы мен тар көшелері бар көне қала"),
            ("Дюден сарқырамалары", "өзен теңізге тікелей құлайтын Анталия жанындағы сарқырамалар"),
            ("Аспендос пен Перге", "әлі күнге дейін жұмыс істейтін рим театры және көне қаланың қирандылары"),
            ("Кёпрюлю шатқалы", "ұлттық саябақтағы рафтинг пен джип-тур"),
            ("Памуккале", "ақ әктас террассалары мен Иерополис; бір күндік сапар"),
        ],
    },
    "Egypt": {
        "ru": [
            ("Национальный парк Рас-Мохаммед", "коралловые рифы и снорклинг на мысе у Шарма"),
            ("Остров Тиран", "лодочная поездка к рифам Красного моря"),
            ("Монастырь Святой Екатерины и гора Моисея", "поездка в горы Синая на рассвет"),
            ("Наама-Бей и Старый рынок", "набережная, кафе и вечерние прогулки"),
            ("Каир и пирамиды Гизы", "возможны с экскурсией на самолёте или автобусе — это долгая поездка"),
        ],
        "en": [
            ("Ras Mohammed National Park", "coral reefs and snorkelling at the cape near Sharm"),
            ("Tiran Island", "a boat trip to the Red Sea reefs"),
            ("St Catherine's Monastery and Mount Moses", "a trip into the Sinai mountains for sunrise"),
            ("Naama Bay and the Old Market", "the promenade, cafes and evening walks"),
            ("Cairo and the Giza pyramids", "possible as an excursion by plane or coach — a long trip"),
        ],
        "kk": [
            ("Рас-Мохаммед ұлттық саябағы", "Шарм маңындағы мүйістегі маржан рифтері және снорклинг"),
            ("Тиран аралы", "Қызыл теңіздегі рифтерге қайықпен сапар"),
            ("Әулие Екатерина монастыры және Мұса тауы", "таң атар алдында Синай тауларына сапар"),
            ("Наама-Бей және Көне базар", "жағалау, кафелер және кешкі серуен"),
            ("Каир және Гиза пирамидалары", "ұшақпен немесе автобуспен экскурсия ретінде мүмкін — бұл ұзақ сапар"),
        ],
    },
    "UAE": {
        "ru": [
            ("Бурдж-Халифа", "самое высокое здание мира со смотровыми площадками"),
            ("Dubai Mall и фонтан", "торговый центр с аквариумом и вечерним шоу фонтанов"),
            ("Пальма Джумейра", "остров-пальма с пляжами и курортами, включая Atlantis"),
            ("Старый Дубай", "район Аль-Фахиди, ручей Дубай-Крик, рынки специй и золота"),
            ("Сафари по пустыне", "дюны, закат и ужин в лагере"),
            ("Абу-Даби", "мечеть шейха Зайда — поездка на день"),
        ],
        "en": [
            ("Burj Khalifa", "the tallest building in the world with observation decks"),
            ("Dubai Mall and the fountain", "a shopping mall with an aquarium and an evening fountain show"),
            ("Palm Jumeirah", "the palm-shaped island with beaches and resorts, including Atlantis"),
            ("Old Dubai", "the Al Fahidi district, Dubai Creek and the spice and gold souks"),
            ("Desert safari", "dunes, sunset and dinner in a camp"),
            ("Abu Dhabi", "the Sheikh Zayed Mosque — a day trip"),
        ],
        "kk": [
            ("Бурдж-Халифа", "шолу алаңдары бар әлемдегі ең биік ғимарат"),
            ("Dubai Mall және субұрқақ", "аквариумы бар сауда орталығы және кешкі субұрқақ шоуы"),
            ("Пальма Джумейра", "жағажайлары мен курорттары, соның ішінде Atlantis бар пальма пішінді арал"),
            ("Көне Дубай", "Әл-Фахиди ауданы, Дубай-Крик және дәмдеуіштер мен алтын базарлары"),
            ("Шөлдегі сафари", "құмды төбелер, күн батуы және лагерьдегі кешкі ас"),
            ("Абу-Даби", "шейх Зайд мешіті — бір күндік сапар"),
        ],
    },
    "Thailand": {
        "ru": [
            ("Большой Будда", "45-метровая статуя на холме с видом на остров"),
            ("Старый город Пхукета", "цветные китайско-португальские дома, кафе и воскресный рынок"),
            ("Ват Чалонг", "самый крупный буддийский храм острова"),
            ("Острова Пхи-Пхи", "лодочная поездка на день к лагунам и пляжу Майя-Бей"),
            ("Залив Пханг-Нга", "скалы и пещеры, «остров Джеймса Бонда»"),
            ("Бангкок", "дворцы и храмы — можно добавить на 2–3 ночи"),
        ],
        "en": [
            ("Big Buddha", "a 45-metre statue on a hill overlooking the island"),
            ("Phuket Old Town", "colourful Sino-Portuguese houses, cafes and a Sunday market"),
            ("Wat Chalong", "the island's largest Buddhist temple"),
            ("Phi Phi Islands", "a day boat trip to lagoons and Maya Bay"),
            ("Phang Nga Bay", "limestone cliffs and caves, the \"James Bond island\""),
            ("Bangkok", "palaces and temples — it can be added for 2–3 nights"),
        ],
        "kk": [
            ("Үлкен Будда", "аралға қарап тұрған төбедегі 45 метрлік мүсін"),
            ("Пхукеттің көне қаласы", "түрлі-түсті қытай-португал үйлері, кафелер және жексенбілік базар"),
            ("Ват Чалонг", "аралдағы ең үлкен буддалық ғибадатхана"),
            ("Пхи-Пхи аралдары", "лагуналар мен Майя-Бей жағажайына бір күндік қайық сапары"),
            ("Пханг-Нга шығанағы", "жартастар мен үңгірлер, «Джеймс Бонд аралы»"),
            ("Бангкок", "сарайлар мен ғибадатханалар — 2–3 түнге қосуға болады"),
        ],
    },
    "Maldives": {
        "ru": [
            ("Домашний риф", "снорклинг прямо у виллы — кораллы, рифовые акулы и черепахи"),
            ("Песчаные косы", "лодочные поездки на отмели посреди океана"),
            ("Дельфины на закате", "вечерняя лодочная прогулка"),
            ("Мале", "столица: Пятничная мечеть и рыбный рынок — на день"),
        ],
        "en": [
            ("The house reef", "snorkelling from your villa — corals, reef sharks and turtles"),
            ("Sandbanks", "boat trips to shoals in the middle of the ocean"),
            ("Sunset dolphin cruise", "an evening boat ride"),
            ("Malé", "the capital: the Friday Mosque and fish market — a day trip"),
        ],
        "kk": [
            ("Үй рифі", "вилланың жанында снорклинг — маржандар, риф акулалары және тасбақалар"),
            ("Құм жалдары", "мұхиттың ортасындағы таяз жерлерге қайықпен сапар"),
            ("Күн батарда дельфиндер", "кешкі қайық серуені"),
            ("Мале", "астана: Жұма мешіті мен балық базары — бір күндік серуен"),
        ],
    },
    "Georgia": {
        "ru": [
            ("Батумский бульвар и башня Алфавит", "набережная, колесо обозрения и вечерняя подсветка"),
            ("Ботанический сад", "холмы над Зелёным мысом с видом на море"),
            ("Водопад Махунцети", "каменный мост царицы Тамары и водопад в окрестностях"),
            ("Каньон Мартвили", "лодочная поездка по каньону; экскурсия на день"),
            ("Тбилиси", "старый город и серные бани — отдельная поездка"),
        ],
        "en": [
            ("Batumi Boulevard and Alphabet Tower", "the seafront, a Ferris wheel and evening lights"),
            ("The Botanical Garden", "hills above Green Cape with sea views"),
            ("Makhuntseti waterfall", "Queen Tamar's stone bridge and a waterfall nearby"),
            ("Martvili Canyon", "a boat ride through the canyon; a full-day trip"),
            ("Tbilisi", "the old town and sulphur baths — a separate trip"),
        ],
        "kk": [
            ("Батуми бульвары және Әліпби мұнарасы", "теңіз жағасы, шолу дөңгелегі және кешкі жарық"),
            ("Ботаникалық бақ", "Жасыл мүйіс үстіндегі теңізді шолуға болатын төбелер"),
            ("Махунцети сарқырамасы", "патшайым Тамар көпірі және маңындағы сарқырама"),
            ("Мартвили шатқалы", "шатқалда қайықпен серуен; бір күндік экскурсия"),
            ("Тбилиси", "көне қала және күкіртті моншалар — бөлек сапар"),
        ],
    },
    "Sri Lanka": {
        "ru": [
            ("Форт Галле", "старая голландская крепость с кафе и видом на океан"),
            ("Река Бентота", "поездка на лодке по мангровым зарослям"),
            ("Черепашья ферма Косгода", "центр спасения морских черепах"),
            ("Мирисса", "наблюдение за китами с ноября по апрель"),
            ("Элла и Сигирия", "горы, чайные плантации и скала-крепость — отдельная поездка вглубь острова"),
        ],
        "en": [
            ("Galle Fort", "an old Dutch fortress with cafes and ocean views"),
            ("The Bentota river", "a boat trip through the mangroves"),
            ("Kosgoda turtle hatchery", "a sea turtle rescue centre"),
            ("Mirissa", "whale watching from November to April"),
            ("Ella and Sigiriya", "mountains, tea plantations and the rock fortress — a separate trip inland"),
        ],
        "kk": [
            ("Галле форты", "кафелері мен мұхитқа қарайтын көрінісі бар көне голландиялық қамал"),
            ("Бентота өзені", "мангр тоғайлары арқылы қайықпен сапар"),
            ("Косгода тасбақа фермасы", "теңіз тасбақаларын құтқару орталығы"),
            ("Мирисса", "қарашадан сәуірге дейін киттерді бақылау"),
            ("Элла және Сигирия", "таулар, шай плантациялары және жартастағы қамал — аралдың ішіне бөлек сапар"),
        ],
    },
    "Indonesia": {
        "ru": [
            ("Храм Улувату", "храм на скале над океаном и танец кечак на закате"),
            ("Танах Лот", "храм на острове у берега — лучше смотреть на закате"),
            ("Убуд", "рисовые террасы Тегаллаланг и Лес обезьян"),
            ("Водопады Бали", "Тегенунган, Гит-Гит и другие"),
            ("Нуса-Пенида", "скала Келингкинг и пляжи — поездка на лодке"),
        ],
        "en": [
            ("Uluwatu Temple", "a temple on a cliff above the ocean and a kecak dance at sunset"),
            ("Tanah Lot", "a temple on an islet by the shore — best at sunset"),
            ("Ubud", "the Tegallalang rice terraces and the Monkey Forest"),
            ("Bali's waterfalls", "Tegenungan, Git Git and others"),
            ("Nusa Penida", "the Kelingking cliff and beaches — reached by boat"),
        ],
        "kk": [
            ("Улувату ғибадатханасы", "мұхит үстіндегі жартастағы ғибадатхана және күн батарда кечак биі"),
            ("Танах Лот", "жағалаудағы аралшықта тұрған ғибадатхана — күн батарда көрген дұрыс"),
            ("Убуд", "Тегаллаланг күріш террассалары және Маймылдар орманы"),
            ("Балидің сарқырамалары", "Тегенунган, Гит-Гит және басқалары"),
            ("Нуса-Пенида", "Келингкинг жартасы мен жағажайлар — қайықпен барады"),
        ],
    },
    "Spain": {
        "ru": [
            ("Саграда Фамилия", "собор Гауди, строящийся с 1882 года"),
            ("Парк Гуэль", "мозаики и дома Гауди на холме"),
            ("Готический квартал и Рамбла", "узкие улицы старого города и главный бульвар"),
            ("Каса-Бальо и Каса-Мила", "дома Гауди на Пассеиг-де-Грасия"),
            ("Монжуик", "холм с садами, музеями и видом на порт"),
            ("Монсеррат", "горный монастырь — поездка на полдня"),
        ],
        "en": [
            ("Sagrada Familia", "Gaudi's basilica, under construction since 1882"),
            ("Park Guell", "Gaudi's mosaics and houses on a hill"),
            ("The Gothic Quarter and La Rambla", "narrow old-town streets and the main boulevard"),
            ("Casa Batllo and Casa Mila", "Gaudi's houses on Passeig de Gracia"),
            ("Montjuic", "a hill with gardens, museums and a view of the port"),
            ("Montserrat", "a mountain monastery — a half-day trip"),
        ],
        "kk": [
            ("Саграда Фамилия", "1882 жылдан бері салынып жатқан Гауди соборы"),
            ("Гуэль паркі", "төбедегі Гауди мозаикалары мен үйлері"),
            ("Готикалық квартал және Рамбла", "көне қаланың тар көшелері және басты бульвар"),
            ("Каса-Бальо және Каса-Мила", "Грасия көшесіндегі Гауди үйлері"),
            ("Монжуик", "бақтары, мұражайлары және порт көрінісі бар төбе"),
            ("Монсеррат", "таудағы монастырь — жарты күндік сапар"),
        ],
    },
}

# Words that turn a message into "what is there to see" (matched as substrings of the lower-cased text).
SIGHT_WORDS = (
    "достопримечательн", "что посмотреть", "что посмотр", "что можно посмотреть", "что интересного", "куда сходить", "куда съездить",
    "чем заняться", "что посетить", "какие места", "интересные места", "экскурси", "sights", "sightseeing", "attractions",
    "things to do", "what to see", "what to do", "places to visit", "worth visiting", "көрікті жер", "көрнекті жер", "көруге болады",
    "не көруге", "қандай жерлер", "қызықты жер", "не істеуге болады", "көретін жер", "көрсе болады",
)


def asks_sights(text: str) -> bool:
    return any(w in text for w in SIGHT_WORDS)


def sights_block(country: str, lang: str) -> str | None:
    data = SIGHTS.get(country)
    if not data:
        return None
    lg = lang if lang in ("ru", "en", "kk") else "en"
    from . import messages as msg  # local import: messages imports nothing from here

    name = msg.COUNTRY_NAMES[lg].get(country, country)
    head = {"ru": f"Что посмотреть — {name}:", "en": f"What to see — {name}:", "kk": f"Не көруге болады — {name}:"}[lg]
    lines = [f"• {title}: {note}" for title, note in data[lg]]
    tail = data.get("tail", {}).get(lg, "")
    return "\n".join([head, *lines]) + (f"\n{tail}" if tail else "")
