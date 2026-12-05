"""Hand-written hotel descriptions (ru, en, kk) for the European and Argentine part of the catalogue.

Each entry is `(russian, english, kazakh)` and states only facts that are stable and checkable (district, landmarks,
architecture, general facilities). Prices, availability and exact board always come from the pricing engine.
"""

from __future__ import annotations

HOTEL_COPY: dict[str, tuple[str, str, str]] = {
    # ── Argentina ───────────────────────────────────────────────────────────────────────────────────────────────
    "Alvear Palace Hotel": (
        "Легендарный отель 1932 года в аристократичной Реколете: классические интерьеры, знаменитый чай, бутики авеню Альвеар и кладбище Реколета в нескольких минутах пешком.",
        "A legendary 1932 grand hotel in elegant Recoleta: classic interiors, a celebrated afternoon tea, the boutiques of Avenida Alvear and Recoleta Cemetery within a short walk.",
        "1932 жылы ашылған аңызға айналған қонақ үй, Реколетаның сәнді ауданында: классикалық интерьер, әйгілі түстен кейінгі шай, Альвеар даңғылының бутиктері және Реколета зираты жаяу жететін жерде.",
    ),
    "NH Collection Buenos Aires Centro Histórico": (
        "Современный 5-звёздочный отель в историческом центре на улице Боливар: Майская площадь, Каса-Росада и старые кварталы Монсеррат рядом — удобная база для первого знакомства с городом.",
        "A modern five-star hotel on Calle Bolívar in the historic centre, steps from Plaza de Mayo, the Casa Rosada and the old streets of Monserrat — an easy base for a first look at the city.",
        "Тарихи орталықтағы Боливар көшесінде орналасқан заманауи бес жұлдызды қонақ үй: Мамыр алаңы, Каса-Росада және Монсеррат ауданының көне көшелері қасында — қаламен алғаш танысуға ыңғайлы тірек.",
    ),
    "Panamericano Buenos Aires Hotel": (
        "Городской отель 4★ у Обелиска и в нескольких кварталах от театра Колон: удобно для вечерних прогулок по проспекту 9 Июля, ужинов и шоу танго.",
        "A four-star city hotel by the Obelisco and a few blocks from Teatro Colón: convenient for evening strolls along Avenida 9 de Julio, dinners and tango shows.",
        "Обелиск жанындағы және Колон театрынан бірнеше квартал жердегі төрт жұлдызды қалалық қонақ үй: 9 Шілде даңғылымен кешкі серуенге, кешкі асқа және танго шоуына ыңғайлы.",
    ),
    "Mercure Iguazu Hotel Iru": (
        "Отель 4★ в Пуэрто-Игуасу, аргентинском городе у водопадов: удобная база для поездки в национальный парк Игуасу и к «Глотке дьявола».",
        "A four-star hotel in Puerto Iguazú, the Argentine gateway town to the falls — a practical base for a trip to Iguazú National Park and the Devil's Throat.",
        "Игуасу сарқырамаларына баратын аргентиналық қала — Пуэрто-Игуасудағы төрт жұлдызды қонақ үй: Игуасу ұлттық саябағына және «Шайтан тамағына» барудың ыңғайлы тірегі.",
    ),
    "Gran Meliá Iguazú": (
        "Пятизвёздочный отель на территории национального парка Игуасу: вид на водопады, тропы в нескольких минутах, бассейн и спа среди тропического леса.",
        "A five-star hotel inside Iguazú National Park with views of the falls and walking trails a few minutes away; a pool and spa set in the rainforest.",
        "Игуасу ұлттық саябағының аумағындағы бес жұлдызды қонақ үй: сарқырамалар көрінеді, серуен соқпақтары бірнеше минут жерде; тропикалық орман ішінде бассейн мен спа бар.",
    ),
    # ── Spain · Costa Brava ─────────────────────────────────────────────────────────────────────────────────────
    "Hostal de la Gavina": (
        "Историческая жемчужина Коста-Бравы, отель 5★ в курортном посёлке С'Агаро: сады над бухтой, выход к морю и спокойная романтичная атмосфера.",
        "A historic five-star pearl of the Costa Brava in the S'Agaró estate: gardens above the bay, access to the sea and a calm, romantic atmosphere.",
        "Коста-Бравадағы С'Агаро курорттық алабындағы тарихи бес жұлдызды қонақ үй: шығанақ үстіндегі бақтар, теңізге шығу және тыныш романтикалық атмосфера.",
    ),
    "Hotel Aigua Blava": (
        "Отель 4★ на скалистом мысе над бухтой Форнельс близ Бегура: террасы над морем, сосны и семейная атмосфера — для тех, кто ищет тишину и красивые бухты.",
        "A four-star hotel on a rocky headland above Fornells Bay near Begur: terraces over the sea, pine trees and a family atmosphere; for those who want calm and beautiful coves.",
        "Бегур маңындағы Форнельс шығанағының үстіндегі жартасты мүйістегі төрт жұлдызды қонақ үй: теңіз үстіндегі терассалар, қарағайлар және отбасылық атмосфера; тыныштық пен әдемі шығанақтарды қалайтындарға.",
    ),
    "Gran Hotel Reymar": (
        "Отель 4★ у пляжа Мар-Менуда в Тосса-де-Мар: бассейн, спа и вид на крепостные стены старого города; до центра около 10 минут пешком.",
        "A four-star hotel by Mar Menuda beach in Tossa de Mar: a pool, a spa and views of the old town walls; the centre is about ten minutes on foot.",
        "Тосса-де-Мардағы Мар-Менуда жағажайының жанындағы төрт жұлдызды қонақ үй: бассейн, спа және көне қала қабырғаларына көрініс; орталыққа жаяу шамамен 10 минут.",
    ),
    "Hotel Santa Marta": (
        "Отель 4★ в сосновом лесу над пляжем Санта-Кристина в Льорет-де-Мар: терраса с видом на море, бассейны и спокойный отдых рядом с оживлённым курортом.",
        "A four-star hotel in a pine wood above Santa Cristina beach in Lloret de Mar: a sea-view terrace, pools and a quiet stay close to the lively resort.",
        "Льорет-де-Мардағы Санта-Кристина жағажайының үстіндегі қарағайлы орманда орналасқан төрт жұлдызды қонақ үй: теңізге қараған терраса, бассейндер және тіршілігі қайнаған курорттың жанындағы тыныш демалыс.",
    ),
    "Rosamar & Spa": (
        "Отель 4★ рядом с пляжем Льорет-де-Мар: четыре открытых бассейна, спа и виды на море; для семей и компаний, которые любят активный курорт.",
        "A four-star hotel near the beach in Lloret de Mar: four outdoor pools, a spa and sea views; for families and groups who like a lively resort.",
        "Льорет-де-Мардағы жағажайға жақын төрт жұлдызды қонақ үй: ашық ауадағы төрт бассейн, спа және теңіз көрінісі; белсенді курортты ұнататын отбасылар мен топтарға.",
    ),
    # ── Italy ───────────────────────────────────────────────────────────────────────────────────────────────────
    "Hotel de Russie": (
        "Романтичный 5★ отель Rocco Forte между площадью дель Пополо и Испанской лестницей: тихий террасный сад, спа и итальянская кухня в самом центре Рима.",
        "A romantic five-star Rocco Forte hotel between Piazza del Popolo and the Spanish Steps: a quiet terraced garden, a spa and Italian cuisine in the heart of Rome.",
        "Дель Пополо алаңы мен Испан баспалдағының арасындағы романтикалық бес жұлдызды Rocco Forte қонақ үйі: тыныш террасалы бақ, спа және Римнің қақ ортасындағы итальян асханасы.",
    ),
    "Hotel Artemide": (
        "Элегантный отель 4★ на виа Национале: рядом Оперный театр и вокзал Термини, к Треви и Колизею можно дойти пешком; терраса на крыше.",
        "An elegant four-star hotel on Via Nazionale: the Opera House and Termini station are close, Trevi Fountain and the Colosseum are within walking distance; a rooftop terrace.",
        "Виа Национале көшесіндегі талғампаз төрт жұлдызды қонақ үй: опера театры мен Термини вокзалы жақын, Треви субұрқағы мен Колизейге жаяу баруға болады; төбесінде терраса бар.",
    ),
    "Hotel Quirinale": (
        "Классический отель 4★ в центре Рима рядом с Оперным театром и вокзалом Термини: тихий внутренний сад и просторные номера — разумный выбор для городского уикенда.",
        "A classic four-star hotel in central Rome next to the Opera House and Termini station: a quiet garden courtyard and roomy rooms — a sensible choice for a city break.",
        "Рим орталығындағы Опера театры мен Термини вокзалының жанындағы классикалық төрт жұлдызды қонақ үй: тыныш ішкі бақ және кең бөлмелер — қала демалысына тиімді таңдау.",
    ),
    "Grand Hotel Rimini": (
        "Знаменитый 5★ отель 1908 года в стиле либерти, любимое место Федерико Феллини: у парка его имени, рядом песчаный пляж Римини и старый город.",
        "A famous five-star Liberty-style hotel from 1908, beloved by Federico Fellini: beside the park named after him, close to Rimini's sandy beach and the old town.",
        "1908 жылғы әйгілі бес жұлдызды «либерти» стиліндегі қонақ үй, Федерико Феллинидің сүйікті орны: оның есімі берілген саябақтың жанында, Римини құмды жағажайы мен көне қалаға жақын.",
    ),
    "Hotel Ambasciatori": (
        "Отель 4★ на набережной Виале Веспуччи, прямо у моря: песчаный пляж Римини рядом, есть бассейн и ресторан.",
        "A four-star hotel on the Viale Vespucci seafront, right by the sea: Rimini's sandy beach next door, a pool and a restaurant.",
        "Виале Веспуччи жағалауындағы төрт жұлдызды қонақ үй, теңіздің жағасында: Римининің құмды жағажайы қасында, бассейні мен мейрамханасы бар.",
    ),
    # ── France ──────────────────────────────────────────────────────────────────────────────────────────────────
    "Le Meurice": (
        "Дворцовый отель 5★ на улице Риволи напротив сада Тюильри: интерьеры в духе Версаля, высокая кухня и пешая прогулка до Лувра.",
        "A palace-style five-star hotel on Rue de Rivoli facing the Tuileries Garden: Versailles-inspired interiors, fine dining, and the Louvre a short walk away.",
        "Тюильри бағына қарама-қарсы Риволи көшесіндегі сарай үлгісіндегі бес жұлдызды қонақ үй: Версальден шабыттанған интерьер, жоғары деңгейлі мейрамханалар, Луврға жаяу жетуге болады.",
    ),
    "Mercure Paris Centre Tour Eiffel": (
        "Отель 4★ в 15-м округе у станции метро Бир-Акейм: до Эйфелевой башни и набережной Сены можно дойти пешком; спокойный район и разумная для Парижа цена.",
        "A four-star hotel in the 15th arrondissement near Bir-Hakeim metro: the Eiffel Tower and the Seine quays are within walking distance; a calm district and sensible value for Paris.",
        "Бир-Акейм метросының жанындағы 15-аудандағы төрт жұлдызды қонақ үй: Эйфель мұнарасы мен Сена жағалауына жаяу баруға болады; тыныш аудан және Париж үшін тиімді баға.",
    ),
    "ibis Paris Tour Eiffel Cambronne 15ème": (
        "Недорогой отель 3★ в 15-м округе: станция метро Cambronne рядом, до Эйфелевой башни около 15 минут пешком — для тех, кто едет за городом, а не за номером.",
        "A good-value three-star hotel in the 15th arrondissement: Cambronne metro is next door and the Eiffel Tower is about a 15-minute walk — for those who come for the city, not the room.",
        "15-ауданындағы тиімді үш жұлдызды қонақ үй: Cambronne метросы қасында, Эйфель мұнарасына жаяу шамамен 15 минут — бөлмеге емес, қалаға келетіндерге.",
    ),
    "Hôtel Negresco": (
        "Историческая жемчужина Английской набережной в Ницце: розовый купол, коллекция произведений искусства в интерьерах и вид на Средиземное море; пляж через дорогу.",
        "The historic landmark of Nice's Promenade des Anglais: a pink dome, an art collection in the interiors and views of the Mediterranean; the beach is across the road.",
        "Ниццадағы Ағылшындар жағалауының тарихи белгісі: қызғылт күмбез, интерьердегі өнер туындыларының жинағы және Жерорта теңізіне көрініс; жағажай жолдың арғы бетінде.",
    ),
    "Westminster Hôtel & Spa Nice": (
        "Отель 4★ на Английской набережной, 27: терраса с видом на море и спа; Старый город и рынок Кур-Салея — около 15 минут пешком вдоль моря.",
        "A four-star hotel at 27 Promenade des Anglais with a sea-view terrace and a spa; the Old Town and Cours Saleya market are about 15 minutes' walk along the seafront.",
        "Ағылшындар жағалауындағы (27-үй) төрт жұлдызды қонақ үй: теңізге қараған терраса мен спа бар; Көне қала мен Cours Saleya базарына теңіз жағалап жаяу шамамен 15 минут.",
    ),
    # ── Greece ──────────────────────────────────────────────────────────────────────────────────────────────────
    "Blue Palace, a Luxury Collection Resort": (
        "Роскошный курорт 5★ на мысе Плака близ Элунды: бунгало с собственными бассейнами, виды на остров Спиналонга и залив Мирабелло; тишина и романтика.",
        "A luxurious five-star resort on the Plaka headland near Elounda: bungalows with private pools, views of Spinalonga island and Mirabello Bay; quiet and romantic.",
        "Элунда маңындағы Плака мүйісіндегі сәнді бес жұлдызды курорт: жеке бассейні бар бунгалолар, Спиналонга аралы мен Мирабелло шығанағына көрініс; тыныштық пен романтика.",
    ),
    "Creta Maris Beach Resort": (
        "Большой семейный курорт 5★ у моря в Херсонисосе: пляж, бассейны, анимация и детские программы по системе «всё включено»; ночная жизнь Херсонисоса рядом.",
        "A large five-star family resort by the sea in Hersonissos: a beach, pools, entertainment and children's programmes on an all-inclusive board; the nightlife of Hersonissos is close by.",
        "Херсонисостағы теңіз жағасындағы үлкен бес жұлдызды отбасылық курорт: жағажай, бассейндер, анимация және балаларға арналған бағдарламалар, «бәрі қосылған» жүйесі; Херсонисостың түнгі өмірі жақын.",
    ),
    "Mitsis Rinela Beach Resort & Spa": (
        "Курорт 5★ «всё включено» на песчаном пляже Коккини-Хани с «Голубым флагом»: бассейны с детскими секциями, спа Zeen и несколько ресторанов; между Ираклионом и Херсонисосом.",
        "A five-star all-inclusive resort on the Blue Flag sandy beach of Kokkini Hani: pools with children's sections, the Zeen spa and several restaurants; between Heraklion and Hersonissos.",
        "«Көк ту» белгісі бар Коккини-Хани құмды жағажайындағы бес жұлдызды «бәрі қосылған» курорт: балаларға арналған бөлімі бар бассейндер, Zeen спасы және бірнеше мейрамхана; Ираклион мен Херсонисостың арасында.",
    ),
    "Rodos Palace": (
        "Крупный курорт 5★ на пляже Иксия в нескольких километрах от города Родос: бассейны, детский клуб, спа и несколько ресторанов; полупансион.",
        "A large five-star resort on Ixia beach a few kilometres from Rhodes Town: pools, a kids' club, a spa and several restaurants; half board.",
        "Родос қаласынан бірнеше шақырым жердегі Иксия жағажайындағы ірі бес жұлдызды курорт: бассейндер, балалар клубы, спа және бірнеше мейрамхана; жартылай пансион.",
    ),
    "Sun Beach Resort Complex": (
        "Курорт 4★ на пляже Иалисос, в 10 минутах езды от города Родос и аэропорта: три бассейна, мини-гольф и бесплатный детский клуб — разумный выбор для семьи.",
        "A four-star resort on Ialyssos beach, a 10-minute drive from Rhodes Town and the airport: three pools, mini-golf and a free kids' club; a sensible choice for families.",
        "Иалисос жағажайындағы төрт жұлдызды курорт, Родос қаласы мен әуежайдан 10 минуттық жол: үш бассейн, мини-гольф және тегін балалар клубы; отбасыға тиімді таңдау.",
    ),
    # ── Czechia ─────────────────────────────────────────────────────────────────────────────────────────────────
    "Augustine, a Luxury Collection Hotel": (
        "Пятизвёздочный отель в бывшем августинском монастыре XIII века на Малой Стране, у подножия Пражского Града: монастырский сад, камерная атмосфера и Карлов мост пешком.",
        "A five-star hotel in a former 13th-century Augustinian monastery in Malá Strana, below Prague Castle: a monastery garden, a quiet atmosphere and the Charles Bridge on foot.",
        "Мала Странадағы XIII ғасырдағы бұрынғы августин монастырінде орналасқан бес жұлдызды қонақ үй, Прага қамалының етегінде: монастырь бағы, тыныш атмосфера және Карл көпіріне жаяу жету мүмкіндігі.",
    ),
    "Hotel Paris Prague": (
        "Отель 4★ в стиле модерн рядом с Муниципальным домом и Пороховой башней: роскошные интерьеры начала XX века, до Староместской площади 10 минут пешком.",
        "An Art Nouveau four-star hotel next to the Municipal House and the Powder Tower: lavish early-20th-century interiors and Old Town Square ten minutes away on foot.",
        "Муниципалдық үй мен Мылтық мұнарасының жанындағы модерн стиліндегі төрт жұлдызды қонақ үй: XX ғасыр басындағы сәнді интерьер, Староместская алаңына жаяу 10 минут.",
    ),
    "Hotel Kings Court": (
        "Отель 4★ в самом сердце Старого Города рядом с Муниципальным домом: современные номера, завтрак «шведский стол» и все главные места пешком.",
        "A four-star hotel in the heart of the Old Town beside the Municipal House: modern rooms, a breakfast buffet and every main sight on foot.",
        "Көне қаланың қақ ортасындағы, Муниципалдық үйдің жанындағы төрт жұлдызды қонақ үй: заманауи бөлмелер, таңғы ас буфеті және барлық негізгі көрікті жерлерге жаяу баруға болады.",
    ),
    "Century Old Town Prague - MGallery": (
        "Дизайнерский отель 4★ в историческом здании в Старом Городе, недалеко от Пороховой башни: стильные номера и атмосфера старой Праги.",
        "A designer four-star hotel in a historic building in the Old Town near the Powder Tower: stylish rooms and an old-Prague atmosphere.",
        "Көне қаладағы тарихи ғимараттағы, Мылтық мұнарасына жақын дизайнерлік төрт жұлдызды қонақ үй: сәнді бөлмелер және ескі Прага атмосферасы.",
    ),
    "Hotel Axa": (
        "Недорогой отель 3★ в здании в стиле функционализма 1930-х на улице На-Поржичи: Староместская и Вацлавская площади в нескольких минутах пешком; есть бассейн и сауна.",
        "A budget-friendly three-star hotel in a 1930s Functionalist building on Na Poříčí: Old Town Square and Wenceslas Square are minutes away on foot; there is a pool and a sauna.",
        "На-Поржичи көшесіндегі 1930 жылдардағы функционализм стиліндегі ғимараттағы тиімді үш жұлдызды қонақ үй: Староместская және Вацлав алаңдарына жаяу бірнеше минут; бассейн мен сауна бар.",
    ),
    # ── Hungary ─────────────────────────────────────────────────────────────────────────────────────────────────
    "Corinthia Budapest": (
        "Пятизвёздочный отель в здании 1896 года на Большом бульваре: Royal Spa с термальной зоной, просторные номера и атмосфера старого Будапешта; рядом трамвай и метро.",
        "A five-star hotel in an 1896 building on the Grand Boulevard: the Royal Spa with a thermal zone, spacious rooms and old-Budapest atmosphere; trams and the metro nearby.",
        "Үлкен бульвардағы 1896 жылғы ғимараттағы бес жұлдызды қонақ үй: термалды аймағы бар Royal Spa, кең бөлмелер және ескі Будапешт атмосферасы; трамвай мен метро жақын.",
    ),
    "InterContinental Budapest": (
        "Отель 5★ на дунайской набережной в Пеште: виды на Цепной мост и Королевский дворец, до базилики Святого Иштвана и улицы Ваци можно дойти пешком.",
        "A five-star hotel on the Pest embankment of the Danube: views of the Chain Bridge and Buda Castle, with St Stephen's Basilica and Váci utca within walking distance.",
        "Пештегі Дунай жағалауындағы бес жұлдызды қонақ үй: Шынжыр көпірі мен Королдік сарайға көрініс, Әулие Стефан базиликасы мен Ваци көшесіне жаяу жетуге болады.",
    ),
    "Mercure Budapest Korona": (
        "Отель 4★ в историческом центре Пешта у площади Кальвина: Центральный рынок, улица Ваци и дунайская набережная — пешком; удобные номера по разумной цене.",
        "A four-star hotel in historic Pest near Kálvin tér: the Central Market Hall, Váci utca and the Danube embankment are within walking distance; comfortable rooms at a fair price.",
        "Пештің тарихи орталығындағы, Кальвин алаңына жақын төрт жұлдызды қонақ үй: Орталық базарға, Ваци көшесі мен Дунай жағалауына жаяу баруға болады; ыңғайлы бөлмелер және әділ баға.",
    ),
    "Ensana Grand Margaret Island": (
        "Историческая спа-гостиница 4★ на острове Маргит посреди Дуная: тихий парк, термальный комплекс по соседству и быстрый общественный транспорт до центра; для отдыха и оздоровления.",
        "A historic four-star spa hotel on Margaret Island in the middle of the Danube: a quiet park, a thermal complex next door and quick public transport to the centre; for rest and wellness.",
        "Дунай ортасындағы Маргит аралындағы тарихи төрт жұлдызды спа-қонақ үй: тыныш саябақ, қасындағы термалды кешен және орталыққа тез қоғамдық көлік; демалыс пен сауықтыруға.",
    ),
    "Medosz Hotel": (
        "Недорогой отель 3★ в центре Пешта рядом с проспектом Андраши и площадью Октогон: хороший способ увидеть Будапешт пешком и сэкономить на проживании.",
        "A budget-friendly three-star hotel in central Pest near Andrássy Avenue and Oktogon: a good way to see Budapest on foot and save on accommodation.",
        "Андраши даңғылы мен Октогон алаңына жақын, Пешт орталығындағы тиімді үш жұлдызды қонақ үй: Будапештті жаяу көріп, тұруға үнемдеудің жақсы жолы.",
    ),
    # ── Cyprus ──────────────────────────────────────────────────────────────────────────────────────────────────
    "Nissi Beach Resort": (
        "Отель 4★ на первой линии у пляжа Ниси с белым песком: три бассейна, тропический сад и рестораны; популярное место для молодёжи и семей в Айя-Напе.",
        "A four-star beachfront hotel on white-sand Nissi Beach: three pools, a tropical garden and restaurants; a popular spot for young travellers and families in Ayia Napa.",
        "Ақ құмды Ниси жағажайындағы бірінші сызықтағы төрт жұлдызды қонақ үй: үш бассейн, тропикалық бақ және мейрамханалар; Айя-Нападағы жастар мен отбасылар таңдайтын орын.",
    ),
    "Adams Beach Hotel": (
        "Отель 5★ у пляжа в Айя-Напе: просторная территория, бассейны, спа и детская анимация по системе «всё включено»; недалеко от ночной жизни курорта.",
        "A five-star beach hotel in Ayia Napa: spacious grounds, pools, a spa and children's entertainment on an all-inclusive board; close to the resort's nightlife.",
        "Айя-Нападағы жағажайдағы бес жұлдызды қонақ үй: кең аумақ, бассейндер, спа және балаларға арналған анимация, «бәрі қосылған» жүйесі; курорттың түнгі өміріне жақын.",
    ),
    "Amathus Beach Hotel Limassol": (
        "Классический курорт 5★ на берегу в Лимассоле: собственный пляж, бассейны, детский клуб и полупансион; ухоженная территория и хороший сервис.",
        "A classic five-star seafront resort in Limassol: a private beach, pools, a kids' club and half board; well-kept grounds and good service.",
        "Лимассолдағы теңіз жағасындағы классикалық бес жұлдызды курорт: жеке жағажай, бассейндер, балалар клубы және жартылай пансион; көркейтілген аумақ пен жақсы қызмет.",
    ),
    "Parklane, a Luxury Collection Resort & Spa, Limassol": (
        "Люксовый курорт 5★ на побережье Лимассола: бассейны, спа, пляж и виды на Средиземное море; для романтического или спокойного отдыха.",
        "A luxury five-star resort on the Limassol coast: pools, a spa, a beach and Mediterranean views; for a romantic or restful holiday.",
        "Лимассол жағалауындағы сәнді бес жұлдызды курорт: бассейндер, спа, жағажай және Жерорта теңізіне көрініс; романтикалық немесе тыныш демалысқа.",
    ),
    "Four Seasons Hotel Limassol": (
        "Отель 5★ на первой линии в Лимассоле: собственный пляж, большие бассейны, спа и детский клуб; стильные номера и рестораны для семей и пар.",
        "A five-star beachfront hotel in Limassol: a private beach, large pools, a spa and a kids' club; stylish rooms and restaurants for families and couples.",
        "Лимассолдағы бірінші сызықтағы бес жұлдызды қонақ үй: жеке жағажай, үлкен бассейндер, спа және балалар клубы; отбасылар мен жұптарға арналған сәнді бөлмелер мен мейрамханалар.",
    ),
    # ── Germany ─────────────────────────────────────────────────────────────────────────────────────────────────
    "Bayerischer Hof": (
        "Классический отель 5★ в нескольких минутах ходьбы от Мариенплац: спа на крыше с видом на город, бары и рестораны, традиционный баварский сервис.",
        "A classic five-star hotel a few minutes' walk from Marienplatz: a rooftop spa with city views, bars and restaurants and traditional Bavarian service.",
        "Мариенплацтан бірнеше минут жаяу жердегі классикалық бес жұлдызды қонақ үй: қала көрінісі бар төбесіндегі спа, барлар мен мейрамханалар, дәстүрлі бавар қызметі.",
    ),
    "Hilton Munich City": (
        "Отель 4★ у станции S-Bahn Rosenheimer Platz: быстрая дорога до Мариенплац и главного вокзала, рядом Немецкий музей; для делового и городского отдыха.",
        "A four-star hotel by Rosenheimer Platz S-Bahn station: a quick ride to Marienplatz and the main station, with the Deutsches Museum nearby; for business and city breaks.",
        "Rosenheimer Platz S-Bahn стансасының жанындағы төрт жұлдызды қонақ үй: Мариенплац пен вокзалға тез жетуге болады, Неміс мұражайы қасында; іскерлік және қала демалысына.",
    ),
    "Motel One München-Sendlinger Tor": (
        "Стильный отель 3★ с дизайнерским лобби у Зендлингер-Тор: старый город и Виктуалиенмаркт рядом, цены ниже, чем в большинстве центральных отелей.",
        "A stylish three-star design hotel at Sendlinger Tor: the Old Town and Viktualienmarkt are close, at lower prices than most central hotels.",
        "Зендлингер Тор маңындағы дизайнерлік лобби бар сәнді үш жұлдызды қонақ үй: көне қала мен Викталиенмаркт жақын, бағасы орталықтағы көптеген қонақ үйлерден төмен.",
    ),
    "Hotel Adlon Kempinski Berlin": (
        "Легендарный отель 5★ у Бранденбургских ворот на Унтер-ден-Линден: роскошные номера, высокая кухня и спа; рядом Рейхстаг, Музейный остров и Тиргартен.",
        "A legendary five-star hotel beside the Brandenburg Gate on Unter den Linden: luxurious rooms, fine dining and a spa; the Reichstag, Museum Island and the Tiergarten are close.",
        "Унтер-ден-Линден бойындағы Бранденбург қақпасының жанындағы аңызға айналған бес жұлдызды қонақ үй: сәнді бөлмелер, мейрамханалар және спа; Рейхстаг, Мұражайлар аралы және Тиргартен жақын.",
    ),
    "Hotel Indigo Berlin - Ku'damm": (
        "Дизайнерский отель 4★ в Шарлоттенбурге: пять минут пешком до Курфюрстендамм и церкви кайзера Вильгельма, рядом вокзал Zoologischer Garten и зоопарк.",
        "A designer four-star hotel in Charlottenburg: five minutes on foot to Kurfürstendamm and the Kaiser Wilhelm Memorial Church, with Zoologischer Garten station and the zoo nearby.",
        "Шарлоттенбургтегі дизайнерлік төрт жұлдызды қонақ үй: Курфюрстендамм мен Кайзер Вильгельм шіркеуіне жаяу бес минут, Zoologischer Garten вокзалы мен хайуанаттар бағы жақын.",
    ),
    # ── Austria ─────────────────────────────────────────────────────────────────────────────────────────────────
    "Hotel Sacher Wien": (
        "Знаменитый отель 5★ за Венской оперой: тот самый торт «Захер», красные интерьеры с антиквариатом, Хофбург и Штефансплац — пешком.",
        "The famous five-star hotel behind the Vienna State Opera: the original Sachertorte, red-and-antique interiors and the Hofburg and Stephansplatz on foot.",
        "Вена мемлекеттік операсының артындағы әйгілі бес жұлдызды қонақ үй: нағыз «Захер» торты, антиквариатқа толы қызыл интерьер, Хофбург пен Штефансплацқа жаяу баруға болады.",
    ),
    "Hotel Imperial, a Luxury Collection Hotel": (
        "Императорский отель 5★ на Рингштрассе в бывшем дворце XIX века: мраморные лестницы, люстры и безупречный сервис; рядом Венская опера и Музикферайн.",
        "An imperial five-star hotel on the Ringstrasse in a former 19th-century palace: marble staircases, chandeliers and impeccable service; the State Opera and the Musikverein are close.",
        "Рингштрасседегі XIX ғасырдағы бұрынғы сарайда орналасқан императорлық бес жұлдызды қонақ үй: мәрмәр баспалдақтар, люстралар және мінсіз қызмет; Мемлекеттік опера мен Музикферайн жақын.",
    ),
    "Hotel Regina Wien": (
        "Классический отель 4★ напротив Вотивкирхе у Рингштрассе: университет, Ратуша и кофейни в 10 минутах пешком; тихие номера и семейная атмосфера.",
        "A classic four-star hotel opposite the Votivkirche by the Ringstrasse: the University, the Rathaus and coffee houses within ten minutes on foot; quiet rooms and a family atmosphere.",
        "Рингштрассе жанындағы Вотивкирхенің қарсысындағы классикалық төрт жұлдызды қонақ үй: университет, Ратуша және кофеханалар жаяу 10 минут; тыныш бөлмелер және отбасылық атмосфера.",
    ),
    "Hotel Stefanie": (
        "Старейший отель Вены (известен с 1600 года), 4★ в Леопольдштадте: через канал — Старый город, до Штефансплац 10–15 минут пешком; семейная гостиница с историей.",
        "Vienna's oldest hotel (documented since 1600), a four-star in Leopoldstadt: across the canal from the Old Town, with Stephansplatz 10–15 minutes away on foot; a family-run hotel with history.",
        "Венадағы ең көне қонақ үй (1600 жылдан белгілі), Леопольдштадттағы төрт жұлдызды: арна арғы бетінде Көне қала, Штефансплацқа жаяу 10–15 минут; тарихы бар отбасылық қонақ үй.",
    ),
    "Motel One Wien-Staatsoper": (
        "Дизайнерский отель 3★ недалеко от Венской оперы: Рингштрассе, Карлсплац и Кернтнер-штрассе рядом; компактные уютные номера по доступной цене.",
        "A design-led three-star hotel near the Vienna State Opera: the Ringstrasse, Karlsplatz and Kärntner Strasse close by; compact, cosy rooms at an accessible price.",
        "Вена мемлекеттік операсына жақын дизайнерлік үш жұлдызды қонақ үй: Рингштрассе, Карлсплац және Кернтнер-штрассе қасында; қолжетімді бағадағы шағын, жайлы бөлмелер.",
    ),
    # ── Montenegro ───────────────────────────────────────────────────────────────────────────────────────────────
    "Avala Resort & Villas": (
        "Курортный отель 4★ на склоне над Будвой: белые корпуса и виллы в средиземноморском саду, бассейн, спа и вид на Адриатику; до Старого города — несколько минут.",
        "A four-star resort on the hillside above Budva: white buildings and villas in a Mediterranean garden, a pool, a spa and views over the Adriatic; the Old Town is a few minutes away.",
        "Будва үстіндегі баурайда орналасқан төрт жұлдызды курорттық қонақ үй: жерорта теңізі бағындағы ақ корпустар мен виллалар, бассейн, спа және Адриатика көрінісі; Ескі қала бірнеше минут жерде.",
    ),
    "Splendid Conference & Spa Resort": (
        "Пятизвёздочный курорт у пляжа Бечичи: большой спа-центр, бассейны, детский клуб и конференц-залы; Будва — около трёх километров по набережной и по дороге.",
        "A five-star resort on Bečići beach: a large spa centre, pools, a kids' club and conference halls; Budva is about three kilometres away.",
        "Бечичи жағажайындағы бес жұлдызды курорт: үлкен спа-орталық, бассейндер, балалар клубы және конференц-залдар; Будваға шамамен үш шақырым.",
    ),
    "Iberostar Bellevue": (
        "Семейный отель 4★ в Бечичи с питанием «всё включено»: бассейны, анимация, детская зона; песчано-галечный пляж Бечичи — в нескольких минутах.",
        "A family-friendly four-star in Bečići with all-inclusive board: pools, entertainment and a kids' area; Bečići beach is a few minutes away.",
        "Бечичидегі «бәрі қосылған» форматтағы отбасылық төрт жұлдызды қонақ үй: бассейндер, анимация, балалар аймағы; Бечичи жағажайы бірнеше минут жерде.",
    ),
    "Hotel Astoria Budva": (
        "Городской отель 4★ в Будве недалеко от Старого города и набережной: удобно для вечерних прогулок, пляжных дней и поездок вдоль Будванской ривьеры.",
        "A four-star city hotel in Budva near the Old Town and the seafront: handy for evening walks, beach days and trips along the Budva Riviera.",
        "Будвадағы Ескі қала мен жағалаудың жанындағы төрт жұлдызды қалалық қонақ үй: кешкі серуенге, жағажай күндеріне және Будва ривьерасы бойымен саяхатқа ыңғайлы.",
    ),
    "Huma Kotor Bay Hotel & Villas": (
        "Пятизвёздочный курорт на берегу Которского залива (список ЮНЕСКО): виллы и номера с видом на горы и воду, спа, бассейн; рядом старый Котор и Пераст.",
        "A five-star resort on the shore of the Bay of Kotor (a UNESCO World Heritage area): villas and rooms facing the mountains and the water, a spa and a pool; old Kotor and Perast are close.",
        "Бока-Которска шығанағының жағасындағы (ЮНЕСКО тізімі) бес жұлдызды курорт: тау мен суға қараған виллалар мен нөмірлер, спа, бассейн; көне Котор және Пераст жақын.",
    ),
    # ── Vietnam · Phu Quoc ───────────────────────────────────────────────────────────────────────────────────────
    "Vinpearl Resort & Spa Phu Quoc": (
        "Большой семейный курорт 5★ на северо-западе Фукуока у пляжа Бай-Дай: бассейны, водные горки, детские клубы; парк Vinpearl Land и сафари — рядом. Питание «всё включено».",
        "A large five-star family resort in the north-west of Phu Quoc by Bai Dai beach: pools, water slides and kids' clubs, with Vinpearl Land and the safari park nearby. Rate shown with all-inclusive board.",
        "Фукуоктың солтүстік-батысындағы Бай-Дай жағажайындағы үлкен бес жұлдызды отбасылық курорт: бассейндер, су сырғанақтары, балалар клубтары; Vinpearl Land және сафари-парк жақын. «Бәрі қосылған» тамақтануымен.",
    ),
    "InterContinental Phu Quoc Long Beach Resort": (
        "Пятизвёздочный курорт на длинном песчаном пляже Лонг-Бич: номера и виллы среди тропического сада, спа, бассейны, детский клуб и закаты на западном берегу острова.",
        "A five-star resort on the long sandy Long Beach: rooms and villas in a tropical garden, a spa, pools, a kids' club and sunsets on the island's west coast.",
        "Ұзын құмды Лонг-Бич жағажайындағы бес жұлдызды курорт: тропикалық бақтағы нөмірлер мен виллалар, спа, бассейндер, балалар клубы және аралдың батыс жағалауындағы күннің батуы.",
    ),
    "JW Marriott Phu Quoc Emerald Bay Resort & Spa": (
        "Дизайнерский курорт 5★ в бухте Бай-Кхем на юге острова: оформлен в необычном стиле вымышленного университета Ламарк, с белым песком, бассейнами и спа.",
        "A design-led five-star resort in Bai Khem bay on the island's south coast, styled as the fictional Lamarck University, with white sand, pools and a spa.",
        "Аралдың оңтүстігіндегі Бай-Кхем шығанағындағы дизайнерлік бес жұлдызды курорт: ойдан шығарылған Ламарк университеті стилінде безендірілген, ақ құм, бассейндер және спа бар.",
    ),
    "Novotel Phu Quoc Resort": (
        "Курорт 4★ на пляже Лонг-Бич: бассейны, детский клуб, несколько ресторанов; недалеко от центра Зыонг-Донг с ночным рынком и от аэропорта.",
        "A four-star resort on Long Beach: pools, a kids' club and several restaurants, not far from Duong Dong's night market and the airport.",
        "Лонг-Бич жағажайындағы төрт жұлдызды курорт: бассейндер, балалар клубы, бірнеше мейрамхана; түнгі базары бар Зыонг-Донг орталығына және әуежайға жақын.",
    ),
    "Sol by Meliá Phu Quoc": (
        "Курорт 4★ на западном побережье острова: бассейны, детский клуб, пляж и спокойная атмосфера; хороший вариант для семей без переплаты за 5★.",
        "A four-star resort on the island's west coast: pools, a kids' club, the beach and a relaxed mood — a good family option without paying five-star prices.",
        "Аралдың батыс жағалауындағы төрт жұлдызды курорт: бассейндер, балалар клубы, жағажай және тыныш атмосфера; бес жұлдызды бағасын төлемей отбасыларға жақсы нұсқа.",
    ),
}
