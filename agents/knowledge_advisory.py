"""The ADVISORY layer: 64 popular tourist countries that are NOT in the online hotel catalogue.

The catalogue stays exactly what it was (20 countries, 22 destinations, 110 hotels, instant pricing). For every country below the consultant
only gives a reference — visa regime for Kazakhstan citizens, flight time, best season, the kind of holiday and the nearest catalogue analogues —
honestly saying that there is no automatic hotel calculation for it yet. This module is pure data (no imports from the project) so that
`geo.py` can build its alias tables from it without an import cycle.

Visa classes (for citizens of Kazakhstan):
    free:N     visa-free for N days (N = 0: the term is not stated)
    free?:N    visa-free by the data we have; the manager confirms the term and the conditions
    arrival    visa on arrival or an e-Visa
    evisa      an electronic visa (e-Visa / eTA) applied for online before the trip
    visa       a national visa from the embassy / a visa centre, in advance
    schengen   a Schengen visa
    check      the entry regime depends on the purpose and the term: the manager checks the current rules

Flight: "<hours>|<route>", route "D" = direct flights from Astana and Almaty, "DA" = direct flights from Almaty only,
"H:IST,DXB" = usually one connection through those hubs. Everything is an orientation, never a promise.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

GROUPS = ("asia", "mideast", "europe", "africa", "americas")

HUBS: dict[str, tuple[str, str, str]] = {      # code -> (en, ru, kk)
    "IST": ("Istanbul", "Стамбул", "Стамбұл"), "DXB": ("Dubai", "Дубай", "Дубай"), "DOH": ("Doha", "Доха", "Доха"),
    "AUH": ("Abu Dhabi", "Абу-Даби", "Абу-Даби"), "ICN": ("Seoul", "Сеул", "Сеул"), "PEK": ("Beijing", "Пекин", "Пекин"),
    "FRA": ("Frankfurt", "Франкфурт", "Франкфурт"), "DEL": ("Delhi", "Дели", "Дели"), "BKK": ("Bangkok", "Бангкок", "Бангкок"),
    "GYD": ("Baku", "Баку", "Баку"), "TBS": ("Tbilisi", "Тбилиси", "Тбилиси"), "SIN": ("Singapore", "Сингапур", "Сингапур"),
    "HEL": ("Helsinki", "Хельсинки", "Хельсинки"), "ADD": ("Addis Ababa", "Аддис-Абеба", "Аддис-Абеба"),
}

FORMATS = ("beach", "excursion", "islands", "exotic", "city", "nature")


@dataclass(frozen=True)
class AdvCountry:
    key: str                                   # canonical English name (the key used everywhere in geo / questions)
    group: str
    ru: str
    kk: str
    aliases: tuple[str, ...]                   # exact lower-case forms in any language (names, resorts, cities, case forms)
    stems: tuple[str, ...]                     # Cyrillic stems of 5+ letters (match every case ending and the Kazakh suffixes)
    places: tuple[tuple[str, str, str], ...]   # popular cities / resorts (en, ru, kk) shown in the reply
    visa: str
    flight: str
    best: tuple[int, ...]                      # the best months to go
    fmt: tuple[str, ...]
    analogs: tuple[str, ...]                   # 2-3 catalogue countries

    @property
    def hours(self) -> str:
        return self.flight.split("|")[0]

    @property
    def route(self) -> str:
        return self.flight.split("|")[1]


def _t(s: str) -> tuple[str, ...]:
    return tuple(x.strip() for x in s.split(",") if x.strip())


def _places(s: str) -> tuple[tuple[str, str, str], ...]:
    out = []
    for item in s.split(";"):
        if item.strip():
            en, ru, kk = (p.strip() for p in item.split("|"))
            out.append((en, ru, kk))
    return tuple(out)


# common words / departure cities that must never become a destination alias
_EXCLUDE = frozenset({"split", "bled", "порту", "сплит", "ташкент", "tashkent", "бишкек", "bishkek", "бішкек", "hainan", "хайнань"})


def _c(key: str, group: str, ru: str, kk: str, *, al: str, st: str = "", pl: str, visa: str, fl: str, best: str, fmt: str, an: str) -> AdvCountry:
    aliases = [key.lower(), ru.lower(), kk.lower(), *_t(al)]
    for en, rr, kkk in _places(pl):
        aliases += [en.lower(), rr.lower(), kkk.lower()]
    aliases = [a for a in aliases if a not in _EXCLUDE]
    return AdvCountry(key=key, group=group, ru=ru, kk=kk, aliases=tuple(dict.fromkeys(aliases)), stems=_t(st), places=_places(pl), visa=visa, flight=fl,
                      best=tuple(int(m) for m in best.split(",")), fmt=_t(fmt), analogs=_t(an))


_RAW: list[AdvCountry] = [
    # ── Asia-Pacific (14) ────────────────────────────────────────────────────
    _c("Japan", "asia", "Япония", "Жапония", al="japan,tokyo,osaka,kyoto,япония,японии,японию,японией,токио,осака,осаке,осаку,осакой,киото,жапония,жапонияға,жапониядан",
       st="япони,жапони", pl="Tokyo|Токио|Токио;Osaka|Осака|Осака;Kyoto|Киото|Киото", visa="visa", fl="14–18|H:ICN,PEK,IST", best="3,4,5,10,11", fmt="city,excursion", an="Thailand,Vietnam"),
    _c("South Korea", "asia", "Южная Корея", "Оңтүстік Корея", al="korea,south korea,republic of korea,корея,корее,корею,кореи,кореей,южная корея,южной корее,южной кореи,южную корею,"
       "южной кореей,оңтүстік корея,оңтүстік кореяға,оңтүстік кореяда,сеул,сеуле,seoul,busan,пусан,jeju,чеджу,корейский",
       st="корея,пусан,чеджу", pl="Seoul|Сеул|Сеул;Busan|Пусан|Пусан;Jeju|Чеджу|Чеджу", visa="free:30", fl="6–7|DA", best="4,5,9,10", fmt="city,excursion", an="Vietnam,Thailand"),
    _c("China", "asia", "Китай", "Қытай", al="china,hong kong,beijing,shanghai,китай,китае,китая,китаю,китаем,гонконг,пекин,шанхай,қытай,қытайға,қытайда",
       st="китай,қытай,гонконг,пекин,шанхай", pl="Beijing|Пекин|Пекин;Shanghai|Шанхай|Шанхай;Hong Kong|Гонконг|Гонконг;Hainan|Хайнань|Хайнань", visa="free:30", fl="5–7|DA", best="4,5,9,10", fmt="excursion,city,beach",
       an="Vietnam,Thailand"),
    _c("Malaysia", "asia", "Малайзия", "Малайзия", al="malaysia,kuala lumpur,langkawi,penang,малайзия,малайзии,малайзию,куала лумпур,лангкави,пенанг",
       st="малайзи,лангкав", pl="Kuala Lumpur|Куала-Лумпур|Куала-Лумпур;Langkawi|Лангкави|Лангкави;Penang|Пенанг|Пенанг", visa="free:30", fl="10–14|H:IST,DXB,DOH", best="12,1,2,3", fmt="beach,city,islands", an="Thailand,Indonesia"),
    _c("Singapore", "asia", "Сингапур", "Сингапур", al="singapore,сингапур,сингапуре,сингапура,сингапуру,сингапурға", st="сингапур", pl="Singapore|Сингапур|Сингапур;Sentosa|Сентоса|Сентоса",
       visa="visa", fl="10–13|H:IST,DXB,DOH", best="2,3,4,5,6,7", fmt="city", an="Thailand,UAE"),
    _c("Philippines", "asia", "Филиппины", "Филиппин", al="philippines,boracay,cebu,palawan,manila,филиппины,филиппинах,филиппин,филиппинам,боракай,себу,палаван,манила,манилу",
       st="филиппин,боракай,палаван", pl="Boracay|Боракай|Боракай;Cebu|Себу|Себу;Palawan|Палаван|Палаван", visa="free?:30", fl="14–18|H:ICN,IST,DOH", best="12,1,2,3,4,5", fmt="beach,islands", an="Indonesia,Thailand"),
    _c("India", "asia", "Индия", "Үндістан", al="india,goa,delhi,agra,jaipur,golden triangle,индия,индии,индию,индией,гоа,дели,агра,агру,джайпур,золотой треугольник,үндістан,үндістанға,үндістанда",
       st="индия,индии,индию,үндіст,джайпур", pl="Goa|Гоа|Гоа;Delhi|Дели|Дели;Agra|Агра|Агра;Jaipur|Джайпур|Джайпур", visa="evisa", fl="4–10|DA", best="11,12,1,2,3", fmt="beach,excursion,exotic",
       an="Sri Lanka,Thailand"),
    _c("Cambodia", "asia", "Камбоджа", "Камбоджа", al="cambodia,angkor,siem reap,sihanoukville,камбоджа,камбодже,камбоджу,камбоджи,ангкор,сиемреап,сием рип,сиануквиль",
       st="камбодж,ангкор,сиемреап,сиануквил", pl="Angkor|Ангкор|Ангкор;Siem Reap|Сиемреап|Сиемреап;Sihanoukville|Сиануквиль|Сиануквиль", visa="arrival", fl="10–14|H:BKK,IST,DXB", best="11,12,1,2,3", fmt="excursion,exotic", an="Thailand,Vietnam"),
    _c("Laos", "asia", "Лаос", "Лаос", al="laos,luang prabang,vientiane,лаос,лаосе,лаоса,лаосу,лаосом,луангпрабанг,луанг прабанг,вьентьян,лаосқа,лаоста", pl="Luang Prabang|Луангпрабанг|Луангпрабанг;Vientiane|Вьентьян|Вьентьян",
       visa="arrival", fl="10–14|H:BKK,ICN", best="11,12,1,2", fmt="exotic,excursion,nature", an="Vietnam,Thailand"),
    _c("Nepal", "asia", "Непал", "Непал", al="nepal,kathmandu,pokhara,everest,непал,непале,непала,непалу,катманду,покхара,эверест,непалға,непалда", st="непал", pl="Kathmandu|Катманду|Катманду;Pokhara|Покхара|Покхара",
       visa="arrival", fl="8–12|H:DEL,DXB,IST", best="3,4,5,10,11", fmt="nature,exotic,excursion", an="Sri Lanka,Georgia"),
    _c("Mongolia", "asia", "Монголия", "Моңғолия", al="mongolia,ulaanbaatar,ulan bator,монголия,монголии,монголию,монголией,улан батор,улан-батор,моңғолия,моңғолияға", st="монголи,моңғоли",
       pl="Ulaanbaatar|Улан-Батор|Улан-Батор;Gobi|Гоби|Гоби", visa="free?:0", fl="8–12|H:ICN,PEK,IST", best="6,7,8,9", fmt="nature,exotic", an="Georgia,Montenegro"),
    _c("Taiwan", "asia", "Тайвань", "Тайвань", al="taiwan,taipei,тайвань,тайване,тайваню,тайваня,тайбэй,тайбей", st="тайван", pl="Taipei|Тайбэй|Тайбэй;Kaohsiung|Гаосюн|Гаосюн", visa="check", fl="12–16|H:ICN,BKK,PEK",
       best="3,4,5,10,11", fmt="city,excursion", an="Vietnam,Thailand"),
    _c("Australia", "asia", "Австралия", "Аустралия", al="australia,sydney,melbourne,австралия,австралии,австралию,австралией,сидней,мельбурн,аустралия,аустралияға", st="австрали,аустрал,мельбурн",
       pl="Sydney|Сидней|Сидней;Melbourne|Мельбурн|Мельбурн;Gold Coast|Голд-Кост|Голд-Кост", visa="visa", fl="18–26|H:DXB,DOH,SIN", best="10,11,12,1,2,3", fmt="beach,city,exotic", an="Indonesia,Thailand"),
    _c("New Zealand", "asia", "Новая Зеландия", "Жаңа Зеландия", al="new zealand,auckland,новая зеландия,новой зеландии,новую зеландию,новой зеландией,окленд,жаңа зеландия,жаңа зеландияға",
       pl="Auckland|Окленд|Окленд;Queenstown|Куинстаун|Куинстаун", visa="visa", fl="24–30|H:DXB,DOH,SIN", best="12,1,2,3", fmt="nature,excursion", an="Austria,Montenegro"),

    # ── Middle East, Caucasus, Central Asia (11) ─────────────────────────────
    _c("Qatar", "mideast", "Катар", "Катар", al="qatar,doha,катар,катаре,катара,катару,катаром,доха,дохе,дохи,дохе,қатар,қатарға,қатарда", st="катар,қатар", pl="Doha|Доха|Доха", visa="free:30", fl="5–6|DA",
       best="11,12,1,2,3,4", fmt="city,beach", an="UAE,Turkey"),
    _c("Oman", "mideast", "Оман", "Оман", al="oman,muscat,оман,омане,омана,оману,оманом,маскат,маскате,оманға,оманда", pl="Muscat|Маскат|Маскат;Salalah|Салала|Салала", visa="free?:14", fl="7–9|H:DXB,DOH",
       best="10,11,12,1,2,3", fmt="beach,excursion,exotic", an="UAE,Egypt"),
    _c("Bahrain", "mideast", "Бахрейн", "Бахрейн", al="bahrain,manama,бахрейн,бахрейне,бахрейна,бахрейну,манама,бахрейнге", st="бахрейн", pl="Manama|Манама|Манама", visa="arrival", fl="7–9|H:DXB,DOH,IST",
       best="11,12,1,2,3", fmt="city", an="UAE,Turkey"),
    _c("Saudi Arabia", "mideast", "Саудовская Аравия", "Сауд Арабиясы", al="saudi arabia,saudi,jeddah,riyadh,mecca,medina,umrah,umra,саудовская аравия,саудовской аравии,саудовскую аравию,"
       "аравия,аравии,аравию,аравией,джидда,джидде,эр рияд,рияд,рияде,мекка,мекке,медина,медине,умра,умру,умре,умрой,сауд арабиясы,сауд арабиясына,мекке",
       st="саудовск,саудит,джидд", pl="Jeddah|Джидда|Джидда;Riyadh|Эр-Рияд|Эр-Рияд;Mecca and Medina (Umrah)|Мекка и Медина (умра)|Мекке және Медина (умра)", visa="evisa", fl="6–8|H:DXB,DOH,IST",
       best="10,11,12,1,2,3", fmt="city,excursion", an="UAE,Egypt"),
    _c("Jordan", "mideast", "Иордания", "Иордания", al="jordan,amman,petra,aqaba,dead sea,иордания,иордании,иорданию,иорданией,амман,аммане,петра,акаба,мертвое море,мёртвое море,иорданияға",
       st="иордани,акаба", pl="Amman|Амман|Амман;Petra|Петра|Петра;Aqaba|Акаба|Акаба;Dead Sea|Мёртвое море|Өлі теңіз", visa="arrival", fl="7–9|H:IST,DXB,DOH", best="3,4,5,10,11", fmt="excursion,exotic,beach",
       an="Egypt,UAE"),
    _c("Kuwait", "mideast", "Кувейт", "Кувейт", al="kuwait,кувейт,кувейте,кувейта,кувейту,кувейтке", st="кувейт", pl="Kuwait City|Эль-Кувейт|Эль-Кувейт", visa="evisa", fl="6–8|H:DXB,DOH,IST",
       best="11,12,1,2,3", fmt="city", an="UAE,Turkey"),
    _c("Azerbaijan", "mideast", "Азербайджан", "Әзірбайжан", al="azerbaijan,baku,азербайджан,азербайджане,азербайджана,азербайджану,баку,әзірбайжан,әзірбайжанға,бакуға",
       st="азербайджан,әзірбай", pl="Baku|Баку|Баку;Gabala|Габала|Габала;Sheki|Шеки|Шеки", visa="free:30", fl="4–5|D", best="4,5,6,9,10", fmt="city,excursion,beach", an="Georgia,Turkey"),
    _c("Uzbekistan", "mideast", "Узбекистан", "Өзбекстан", al="uzbekistan,samarkand,bukhara,khiva,узбекистан,узбекистане,узбекистана,узбекистану,самарканд,самарканде,бухара,бухаре,хива,хиве,өзбекстан,өзбекстанға,самарқанд",
       st="узбекистан,өзбекст,самарканд,самарқанд", pl="Tashkent|Ташкент|Ташкент;Samarkand|Самарканд|Самарқанд;Bukhara|Бухара|Бұхара;Khiva|Хива|Хива", visa="free:30", fl="2–3|D", best="3,4,5,9,10",
       fmt="excursion,city", an="Georgia,Turkey"),
    _c("Armenia", "mideast", "Армения", "Армения", al="armenia,yerevan,армения,армении,армению,арменией,ереван,ереване,еревана,арменияға", st="армени,ереван", pl="Yerevan|Ереван|Ереван;Lake Sevan|Севан|Севан",
       visa="free:90", fl="5–8|H:GYD,TBS,IST", best="5,6,9,10", fmt="excursion,nature", an="Georgia,Turkey"),
    _c("Kyrgyzstan", "mideast", "Кыргызстан", "Қырғызстан", al="kyrgyzstan,kirgizia,issyk kul,issyk-kul,bishkek,cholpon ata,кыргызстан,кыргызстане,кыргызстана,киргизия,киргизии,иссык куль,иссык-куль,иссыккуль,бишкек,чолпон ата,"
       "қырғызстан,қырғызстанға,ыстықкөл,ыстык көл", st="кыргызст,киргизи,иссыкку,қырғыз,чолпонат", pl="Issyk-Kul|Иссык-Куль|Ыстықкөл;Bishkek|Бишкек|Бішкек;Cholpon-Ata|Чолпон-Ата|Шолпан-Ата", visa="free:90",
       fl="1–2|DA", best="6,7,8,9", fmt="nature,beach", an="Georgia,Montenegro"),
    _c("Tajikistan", "mideast", "Таджикистан", "Тәжікстан", al="tajikistan,dushanbe,таджикистан,таджикистане,таджикистана,таджикистану,душанбе,тәжікстан,тәжікстанға,памир", st="таджикист,тәжікст,душанбе",
       pl="Dushanbe|Душанбе|Душанбе;Pamir|Памир|Памир", visa="free:30", fl="2–3|DA", best="6,7,8,9", fmt="nature,exotic", an="Georgia,Austria"),

    # ── Europe (21) ──────────────────────────────────────────────────────────
    _c("UK", "europe", "Великобритания", "Ұлыбритания", al="uk,united kingdom,britain,great britain,england,scotland,london,великобритания,великобритании,великобританию,британия,британии,англия,англии,англию,англией,"
       "шотландия,шотландии,лондон,лондоне,лондона,ұлыбритания,ұлыбританияға,англияға,лондонға", st="великобрит,британи,шотланди,лондон,ұлыбрит", pl="London|Лондон|Лондон;Edinburgh|Эдинбург|Эдинбург;Manchester|Манчестер|Манчестер",
       visa="visa", fl="7–9|D", best="5,6,7,8,9", fmt="city,excursion", an="France,Germany"),
    _c("Switzerland", "europe", "Швейцария", "Швейцария", al="switzerland,zurich,geneva,lucerne,швейцария,швейцарии,швейцарию,швейцарией,цюрих,женева,женеве,люцерн,швейцарияға", st="швейцари,цюрих,люцерн",
       pl="Zurich|Цюрих|Цюрих;Geneva|Женева|Женева;Lucerne|Люцерн|Люцерн", visa="schengen", fl="8–12|H:IST,FRA", best="6,7,8,9", fmt="nature,city,excursion", an="Austria,Germany"),
    _c("Netherlands", "europe", "Нидерланды", "Нидерланд", al="netherlands,holland,amsterdam,нидерланды,нидерландах,нидерландов,голландия,голландии,голландию,амстердам,амстердаме,нидерландқа", st="нидерланд,голланди,амстердам",
       pl="Amsterdam|Амстердам|Амстердам;Rotterdam|Роттердам|Роттердам", visa="schengen", fl="7–9|H:IST,FRA", best="4,5,6,7,8,9", fmt="city,excursion", an="Germany,France"),
    _c("Portugal", "europe", "Португалия", "Португалия", al="portugal,lisbon,porto,algarve,португалия,португалии,португалию,португалией,лиссабон,лиссабоне,алгарве,португалияға", st="португали,лиссабон",
       pl="Lisbon|Лиссабон|Лиссабон;Porto|Порту|Порту;Algarve|Алгарве|Алгарве", visa="schengen", fl="9–12|H:IST,FRA", best="5,6,7,8,9,10", fmt="city,beach,excursion", an="Spain,Italy"),
    _c("Belgium", "europe", "Бельгия", "Бельгия", al="belgium,brussels,bruges,бельгия,бельгии,бельгию,бельгией,брюссель,брюсселе,брюгге,бельгияға", st="бельги,брюссел", pl="Brussels|Брюссель|Брюссель;Bruges|Брюгге|Брюгге",
       visa="schengen", fl="8–11|H:IST,FRA", best="5,6,7,8,9", fmt="city,excursion", an="France,Germany"),
    _c("Poland", "europe", "Польша", "Польша", al="poland,warsaw,krakow,польша,польше,польшу,польши,польшей,варшава,варшаве,краков,кракове,польшаға", st="польш,варшав,краков", pl="Warsaw|Варшава|Варшава;Krakow|Краков|Краков;Gdansk|Гданьск|Гданьск",
       visa="schengen", fl="6–9|H:IST,FRA", best="5,6,7,8,9", fmt="city,excursion", an="Czechia,Germany"),
    _c("Croatia", "europe", "Хорватия", "Хорватия", al="croatia,dubrovnik,hvar,croatian,хорватия,хорватии,хорватию,хорватией,дубровник,дубровнике,хвар,хорватияға", st="хорват,дубровник", pl="Dubrovnik|Дубровник|Дубровник;Split|Сплит|Сплит;Hvar|Хвар|Хвар",
       visa="schengen", fl="8–11|H:IST,FRA", best="6,7,8,9", fmt="beach,excursion,islands", an="Montenegro,Greece,Italy"),
    _c("Bulgaria", "europe", "Болгария", "Болгария", al="bulgaria,sunny beach,golden sands,varna,sofia,болгария,болгарии,болгарию,болгарией,солнечный берег,золотые пески,варна,варне,софия,софии,болгарияға", st="болгари,варна",
       pl="Sunny Beach|Солнечный берег|Сани-Бич;Golden Sands|Золотые пески|Алтын құм;Varna|Варна|Варна", visa="schengen", fl="7–9|H:IST", best="6,7,8,9", fmt="beach", an="Turkey,Georgia,Greece"),
    _c("Albania", "europe", "Албания", "Албания", al="albania,tirana,durres,saranda,албания,албании,албанию,албанией,тирана,тиране,дуррес,саранда,албанияға", st="албани,дуррес", pl="Tirana|Тирана|Тирана;Durres|Дуррес|Дуррес;Saranda|Саранда|Саранда",
       visa="free?:90", fl="8–11|H:IST", best="6,7,8,9", fmt="beach,excursion", an="Montenegro,Greece"),
    _c("Serbia", "europe", "Сербия", "Сербия", al="serbia,belgrade,novi sad,сербия,сербии,сербию,сербией,белград,белграде,нови сад,сербияға", st="серби,белград", pl="Belgrade|Белград|Белград;Novi Sad|Нови-Сад|Нови-Сад",
       visa="free:30", fl="7–10|H:IST,GYD", best="5,6,7,8,9", fmt="city,excursion", an="Hungary,Czechia"),
    _c("Bosnia and Herzegovina", "europe", "Босния и Герцеговина", "Босния және Герцеговина", al="bosnia,bosnia and herzegovina,herzegovina,sarajevo,mostar,босния,боснии,боснию,боснией,герцеговина,герцеговины,"
       "сараево,мостар,босния и герцеговина,боснии и герцеговине,боснияға", st="босни,герцеговин,сараев", pl="Sarajevo|Сараево|Сараево;Mostar|Мостар|Мостар", visa="free:30", fl="8–11|H:IST", best="5,6,7,8,9", fmt="excursion,city",
       an="Montenegro,Czechia"),
    _c("Slovenia", "europe", "Словения", "Словения", al="slovenia,ljubljana,bled,словения,словении,словению,словенией,любляна,любляне,блед,словенияға", st="словени,любляна", pl="Ljubljana|Любляна|Любляна;Bled|Блед|Блед",
       visa="schengen", fl="8–11|H:IST,FRA", best="5,6,7,8,9", fmt="nature,excursion", an="Austria,Italy"),
    _c("Slovakia", "europe", "Словакия", "Словакия", al="slovakia,bratislava,словакия,словакии,словакию,словакией,братислава,братиславе,словакияға", st="словаки,братислав", pl="Bratislava|Братислава|Братислава;High Tatras|Высокие Татры|Жоғары Татра",
       visa="schengen", fl="7–10|H:IST,FRA", best="5,6,7,8,9", fmt="city,nature", an="Czechia,Hungary,Austria"),
    _c("Romania", "europe", "Румыния", "Румыния", al="romania,bucharest,transylvania,румыния,румынии,румынию,румынией,бухарест,бухаресте,трансильвания,румынияға", st="румыни,бухарест,трансильван",
       pl="Bucharest|Бухарест|Бухарест;Transylvania|Трансильвания|Трансильвания", visa="schengen", fl="7–10|H:IST", best="5,6,7,8,9", fmt="city,excursion,nature", an="Hungary,Czechia"),
    _c("Norway", "europe", "Норвегия", "Норвегия", al="norway,oslo,bergen,fjords,fjord,норвегия,норвегии,норвегию,норвегией,осло,берген,фьорды,фьорд,норвегияға", st="норвеги,фьорд", pl="Oslo|Осло|Осло;Bergen|Берген|Берген;Fjords|Фьорды|Фьордтар",
       visa="schengen", fl="9–12|H:FRA,IST,HEL", best="6,7,8,12,1,2,3", fmt="nature,excursion", an="Austria,Germany"),
    _c("Sweden", "europe", "Швеция", "Швеция", al="sweden,stockholm,швеция,швеции,швецию,швецией,стокгольм,стокгольме,швецияға", st="швеци,стокгольм", pl="Stockholm|Стокгольм|Стокгольм;Gothenburg|Гётеборг|Гетеборг",
       visa="schengen", fl="8–11|H:IST,FRA", best="5,6,7,8,9", fmt="city,nature", an="Germany,Austria"),
    _c("Finland", "europe", "Финляндия", "Финляндия", al="finland,helsinki,lapland,финляндия,финляндии,финляндию,финляндией,хельсинки,лапландия,лапландии,финляндияға", st="финлянд,хельсинк,лапланд",
       pl="Helsinki|Хельсинки|Хельсинки;Lapland|Лапландия|Лапландия", visa="schengen", fl="6–9|H:IST,FRA,HEL", best="6,7,8,12,1,2,3", fmt="nature,excursion", an="Austria,Czechia"),
    _c("Denmark", "europe", "Дания", "Дания", al="denmark,copenhagen,дания,дании,данию,данией,копенгаген,копенгагене,данияға", st="копенгаген", pl="Copenhagen|Копенгаген|Копенгаген;Aarhus|Орхус|Орхус",
       visa="schengen", fl="8–11|H:IST,FRA", best="5,6,7,8,9", fmt="city", an="Germany,Czechia"),
    _c("Iceland", "europe", "Исландия", "Исландия", al="iceland,reykjavik,исландия,исландии,исландию,исландией,рейкьявик,рейкьявике,исландияға", st="исланд,рейкьявик", pl="Reykjavik|Рейкьявик|Рейкьявик;Blue Lagoon|Голубая лагуна|Көк лагуна",
       visa="schengen", fl="10–16|H:FRA,IST", best="6,7,8,9,12,1,2,3", fmt="nature,exotic", an="Austria,Georgia"),
    _c("Ireland", "europe", "Ирландия", "Ирландия", al="ireland,dublin,ирландия,ирландии,ирландию,ирландией,дублин,дублине,ирландияға", st="ирланд,дублин", pl="Dublin|Дублин|Дублин;Galway|Голуэй|Голуэй;Cliffs of Moher|Утёсы Мохер|Мохер жартастары",
       visa="visa", fl="10–14|H:IST,FRA", best="5,6,7,8,9", fmt="nature,city,excursion", an="Germany,France"),
    _c("Malta", "europe", "Мальта", "Мальта", al="malta,valletta,мальта,мальте,мальту,мальты,мальтой,валлетта,валлетте,мальтаға", pl="Valletta|Валлетта|Валлетта;Gozo|Гозо|Гозо", visa="schengen", fl="8–11|H:IST,FRA",
       best="5,6,7,8,9,10", fmt="beach,city,excursion", an="Italy,Greece,Spain"),

    # ── Africa and the Indian Ocean (8) ──────────────────────────────────────
    _c("Mauritius", "africa", "Маврикий", "Маврикий", al="mauritius,маврикий,маврикии,маврикию,маврикием,маврикийге", st="маврик", pl="Grand Baie|Гран-Бе|Гран-Бе;Le Morne|Ле-Морн|Ле-Морн", visa="free:90",
       fl="11–14|H:DXB,DOH,IST", best="5,6,7,8,9,10,11", fmt="beach,islands", an="Maldives,Sri Lanka"),
    _c("Seychelles", "africa", "Сейшелы", "Сейшел", al="seychelles,mahe,praslin,сейшелы,сейшелах,сейшелов,сейшелам,сейшел,сейшелға,сейшелдер", st="сейшел", pl="Mahé|Маэ|Маэ;Praslin|Праслин|Праслин", visa="free:90",
       fl="9–12|H:DXB,DOH,AUH", best="4,5,9,10,11", fmt="beach,islands", an="Maldives,Sri Lanka"),
    _c("Tanzania", "africa", "Танзания", "Танзания", al="tanzania,zanzibar,serengeti,kilimanjaro,танзания,танзании,танзанию,танзанией,занзибар,занзибаре,занзибара,серенгети,килиманджаро,танзанияға,занзибарға", st="танзани,занзибар",
       pl="Zanzibar|Занзибар|Занзибар;Serengeti|Серенгети|Серенгети;Kilimanjaro|Килиманджаро|Килиманджаро", visa="arrival", fl="10–13|H:DOH,DXB,IST", best="6,7,8,9,10,1,2", fmt="beach,islands,exotic",
       an="Egypt,Sri Lanka"),
    _c("Morocco", "africa", "Марокко", "Марокко", al="morocco,marrakech,casablanca,agadir,марокко,марракеш,марракеше,касабланка,агадир,агадире,марокконың", pl="Marrakech|Марракеш|Марракеш;Agadir|Агадир|Агадир;Casablanca|Касабланка|Касабланка",
       visa="free?:90", fl="8–12|H:IST", best="3,4,5,9,10,11", fmt="excursion,beach,exotic", an="Egypt,Spain"),
    _c("Tunisia", "africa", "Тунис", "Тунис", al="tunisia,hammamet,djerba,sousse,тунис,тунисе,туниса,тунису,тунисом,хаммамет,хаммамете,джерба,джербе,сусс,сусе,тунисте", pl="Hammamet|Хаммамет|Хаммамет;Djerba|Джерба|Джерба;Sousse|Сусс|Сусс",
       visa="free?:90", fl="7–10|H:IST", best="5,6,9,10", fmt="beach", an="Egypt,Turkey"),
    _c("South Africa", "africa", "ЮАР", "Оңтүстік Африка", al="south africa,cape town,johannesburg,юар,южная африка,южной африке,южной африки,южную африку,кейптаун,кейптауне,йоханнесбург,оңтүстік африка,оңтүстік африкаға",
       pl="Cape Town|Кейптаун|Кейптаун;Johannesburg|Йоханнесбург|Йоханнесбург;Kruger Park|Национальный парк Крюгера|Крюгер паркі", visa="visa", fl="13–18|H:DOH,DXB,IST", best="5,6,7,8,9,10",
       fmt="exotic,nature,excursion", an="Egypt,Sri Lanka"),
    _c("Kenya", "africa", "Кения", "Кения", al="kenya,nairobi,mombasa,masai mara,кения,кении,кению,кенией,найроби,момбаса,масаи мара,кенияға", pl="Nairobi|Найроби|Найроби;Masai Mara|Масаи-Мара|Масаи-Мара;Mombasa|Момбаса|Момбаса",
       visa="evisa", fl="10–13|H:IST,DOH,DXB", best="6,7,8,9,10,1,2", fmt="exotic,nature,beach", an="Egypt,Sri Lanka"),
    _c("Namibia", "africa", "Намибия", "Намибия", al="namibia,windhoek,namib,намибия,намибии,намибию,намибией,виндхук,намибияға", st="намиби,виндхук", pl="Windhoek|Виндхук|Виндхук;Sossusvlei|Сосусфлей|Сосусфлей",
       visa="evisa", fl="16–24|H:DOH,DXB,IST", best="5,6,7,8,9,10", fmt="exotic,nature", an="Egypt,Sri Lanka"),

    # ── The Americas and the Caribbean (10) ──────────────────────────────────
    _c("USA", "americas", "США", "АҚШ", al="usa,united states,america,new york,miami,los angeles,las vegas,california,сша,америка,америке,америку,америки,штаты,штатах,нью йорк,нью-йорк,майами,лос анджелес,лас вегас,калифорния,"
       "ақш,ақшқа,америкаға", st="америк,калифорни,майами", pl="New York|Нью-Йорк|Нью-Йорк;Miami|Майами|Майами;Los Angeles|Лос-Анджелес|Лос-Анджелес;Las Vegas|Лас-Вегас|Лас-Вегас", visa="visa",
       fl="14–20|H:IST,FRA", best="5,6,9,10", fmt="city,excursion,beach", an="UAE,Spain"),
    _c("Canada", "americas", "Канада", "Канада", al="canada,toronto,vancouver,канада,канаде,канаду,канады,канадой,торонто,ванкувер,ванкувере,канадаға", pl="Toronto|Торонто|Торонто;Vancouver|Ванкувер|Ванкувер;Niagara Falls|Ниагарский водопад|Ниагара сарқырамасы",
       visa="visa", fl="14–20|H:IST,FRA", best="6,7,8,9", fmt="nature,city", an="Austria,Germany"),
    _c("Mexico", "americas", "Мексика", "Мексика", al="mexico,cancun,playa del carmen,tulum,мексика,мексике,мексику,мексики,мексикой,канкун,канкуне,плая дель кармен,тулум,мексикаға", st="мексик,канкун",
       pl="Cancún|Канкун|Канкун;Playa del Carmen|Плая-дель-Кармен|Плая-дель-Кармен;Tulum|Тулум|Тулум", visa="check", fl="18–24|H:IST,FRA", best="11,12,1,2,3,4", fmt="beach,excursion", an="Maldives,Thailand"),
    _c("Brazil", "americas", "Бразилия", "Бразилия", al="brazil,brasil,rio,rio de janeiro,sao paulo,бразилия,бразилии,бразилию,бразилией,рио,рио де жанейро,рио-де-жанейро,сан паулу,бразилияға", st="бразили",
       pl="Rio de Janeiro|Рио-де-Жанейро|Рио-де-Жанейро;São Paulo|Сан-Паулу|Сан-Паулу;Salvador|Салвадор|Салвадор", visa="check", fl="18–24|H:IST,DOH", best="9,10,11,12,1,2", fmt="beach,city,exotic", an="Argentina,Maldives"),
    _c("Cuba", "americas", "Куба", "Куба", al="cuba,havana,varadero,куба,кубе,кубу,кубы,кубой,гавана,гаване,варадеро,кубаға", pl="Varadero|Варадеро|Варадеро;Havana|Гавана|Гавана", visa="free?:30", fl="18–24|H:IST,FRA",
       best="11,12,1,2,3,4", fmt="beach,exotic,city", an="Maldives,Argentina"),
    _c("Dominican Republic", "americas", "Доминикана", "Доминикана", al="dominican republic,dominicana,punta cana,bavaro,доминикана,доминикане,доминикану,доминиканы,доминиканская республика,доминиканской республике,"
       "пунта кана,пунта-кана,баваро,доминиканаға", st="доминикан", pl="Punta Cana|Пунта-Кана|Пунта-Кана;Bavaro|Баваро|Баваро;Samana|Саманá|Самана", visa="check", fl="16–22|H:IST,FRA", best="12,1,2,3,4",
       fmt="beach", an="Maldives,Thailand"),
    _c("Peru", "americas", "Перу", "Перу", al="peru,cusco,machu picchu,lima,перу,куско,мачу пикчу,мачу-пикчу,лима,перуге", pl="Cusco|Куско|Куско;Machu Picchu|Мачу-Пикчу|Мачу-Пикчу;Lima|Лима|Лима", visa="check", fl="20–26|H:IST,FRA",
       best="5,6,7,8,9,10", fmt="excursion,exotic,nature", an="Argentina"),
    _c("Chile", "americas", "Чили", "Чили", al="chile,santiago,patagonia,atacama,чили,сантьяго,патагония,патагонии,атакама,чилиге", pl="Santiago|Сантьяго|Сантьяго;Patagonia|Патагония|Патагония;Atacama|Атакама|Атакама", visa="check",
       fl="22–28|H:IST,FRA", best="11,12,1,2,3", fmt="nature,excursion,exotic", an="Argentina"),
    _c("Colombia", "americas", "Колумбия", "Колумбия", al="colombia,bogota,cartagena,medellin,колумбия,колумбии,колумбию,колумбией,богота,боготе,картахена,картахене,медельин,колумбияға", st="колумби,картахен",
       pl="Bogotá|Богота|Богота;Cartagena|Картахена|Картахена;Medellín|Медельин|Медельин", visa="check", fl="18–24|H:IST,FRA", best="12,1,2,3,7,8", fmt="city,beach,exotic", an="Argentina,Maldives"),
    _c("Costa Rica", "americas", "Коста-Рика", "Коста-Рика", al="costa rica,коста рика,коста рики,коста рику,коста рикой,коста-рика,коста-рики,коста-рикаға,коста рикаға", pl="San José|Сан-Хосе|Сан-Хосе;Manuel Antonio|Мануэль-Антонио|Мануэль-Антонио",
       visa="check", fl="20–26|H:IST,FRA", best="12,1,2,3,4", fmt="nature,beach,exotic", an="Maldives,Argentina"),
]

ADVISORY_COUNTRIES: dict[str, AdvCountry] = {c.key: c for c in _RAW}
assert len(ADVISORY_COUNTRIES) == 64, len(ADVISORY_COUNTRIES)

# sub-destinations that stay separate names in geo / the older code but are described by one of the countries above
SUB_TO_COUNTRY: dict[str, str] = {"Hainan": "China"}

# Closed, war-torn or unsafe: no tours are formed. name -> (ru, kk, aliases, stems, catalogue analogues)
UNSAFE: dict[str, tuple[str, str, tuple[str, ...], tuple[str, ...], tuple[str, ...]]] = {
    "Afghanistan": ("Афганистан", "Ауғанстан", _t("afghanistan,афганистан,афганистане,афганистана,афганистану,ауғанстан,ауғанстанға"), _t("афганистан,ауғанст"), ("Georgia", "Turkey")),
    "Iraq": ("Ирак", "Ирак", _t("iraq,ирак,ираке,ирака,ираку,ираком,ирақ,ирақта"), _t(""), ("UAE", "Turkey")),
    "Iran": ("Иран", "Иран", _t("iran,tehran,иран,иране,ирана,ирану,ираном,тегеран,тегеране,иранға"), _t("тегеран"), ("UAE", "Turkey")),
    "Syria": ("Сирия", "Сирия", _t("syria,damascus,сирия,сирии,сирию,сирией,дамаск,дамаске,сирияға"), _t("дамаск"), ("Turkey", "Egypt")),
    "Yemen": ("Йемен", "Йемен", _t("yemen,йемен,йемене,йемена,йемену,йеменом,йеменге"), _t("йемен"), ("UAE", "Egypt")),
    "South Sudan": ("Южный Судан", "Оңтүстік Судан", _t("south sudan,южный судан,южного судана,южном судане,южный судан,оңтүстік судан"), _t(""), ("Egypt", "UAE")),
    "Somalia": ("Сомали", "Сомали", _t("somalia,сомали,сомалиге"), _t("сомали"), ("Egypt", "UAE")),
    "North Korea": ("Северная Корея", "Солтүстік Корея", _t("north korea,dprk,северная корея,северной корее,северной кореи,северную корею,кндр,пхеньян,солтүстік корея,солтүстік кореяға"), _t("пхеньян"),
                    ("Vietnam", "Thailand")),
    "Libya": ("Ливия", "Ливия", _t("libya,ливия,ливии,ливию,ливией,ливияға,триполи"), _t(""), ("Egypt", "Turkey")),
    "Sudan": ("Судан", "Судан", _t("sudan,судан,судане,судана,судану,суданом,хартум"), _t("хартум"), ("Egypt", "UAE")),
}


def advisory_for(name: str) -> Optional[AdvCountry]:
    """The advisory record for a canonical name (Hainan is described by China)."""
    return ADVISORY_COUNTRIES.get(SUB_TO_COUNTRY.get(name, name))


def is_unsafe(name: str) -> bool:
    return name in UNSAFE
