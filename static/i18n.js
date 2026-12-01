/**
 * Voyage AI — UI dictionaries (EN / RU / KK).
 * Missing KK keys fall back to RU, then EN (see `t()` in app.js).
 */
'use strict';

const TRANSLATIONS = {
  en: {
    new_itinerary: 'New itinerary',
    hero_eyebrow: 'INTELLIGENT TOUR SELECTION',
    hero_title: 'Voyage AI.<br><span>Your travel</span><br>package assistant',
    hero_desc: 'Intelligent tour selection · indicative package pricing (the tariff is confirmed by a manager at booking).',
    hero_cta: 'Start planning',
    stat_assistant: 'AI assistant',
    stat_resorts: 'Hotels in the catalog',
    stat_destinations: 'Destinations',
    stat_manager: 'Tariff confirmed by a manager',
    section_intro_eyebrow: 'VOYAGE AI ASSISTANT',
    section_intro_title: 'Where shall we take you?',
    section_intro_desc: 'Describe your trip in one message. Voyage AI extracts dates, party and budget, prices flights, rooms and meals together and shows only options that fit your budget.',
    panel_status: 'Voyage AI · parameter extraction',
    panel_sub: 'Natural language search',
    welcome_msg: 'Hello! I am the Voyage AI assistant. Where would you like to go, for how many nights, with how many guests and what budget?',
    send_btn: 'Send',
    input_placeholder: 'e.g. Solo escape to Dubai from Astana for 7 nights, $3,500 budget',
    bespoke_label: 'YOUR SELECTION',
    top5_heading: 'Tailored packages',
    awaiting: 'Awaiting your request',
    analyzing: 'Analyzing your request…',
    typing: 'Voyage AI is thinking…',
    empty_heading: 'Your matches will appear here',
    empty_sub: 'Send a message above or pick one of the sample trips.',
    empty_budget: 'No option fits this budget yet — see the assistant message for the minimum amount.',
    empty_incomplete: 'The assistant needs a few more details to search.',
    results_found: (n) => `${n} matching packages`,
    indicative_note: 'Prices are indicative package estimates (flight + hotel + meals). A manager confirms the final tariff when your request is accepted.',
    err_network: 'Cannot reach the server. Check your connection and try again.',
    err_timeout: 'The request took too long. Please try again.',
    err_rate: 'Too many requests. Please wait a moment and try again.',
    err_server: 'Something went wrong on our side. Please try again.',
    err_generic: 'The request could not be processed.',
    badge_best_value: 'Best value', badge_top_rated: 'Top rated', badge_beachfront: 'Beachfront',
    badge_family: 'Family friendly', badge_ultra_luxury: 'Premium', badge_city_stay: 'City stay',
    badge_recommended: 'Recommended',
    guests_adults: (n) => `${n} adult${n === 1 ? '' : 's'}`,
    guests_children: (n) => `${n} child${n === 1 ? '' : 'ren'}`,
    flight_direct: 'Direct flight', flight_nonstop: 'non-stop',
    flight_indicative: 'Indicative schedule & fare',
    flex_dates_label: 'Nearby departure dates:',
    selected: 'Selected',
    meal_selector_label: 'Meal plan:',
    meal_RO: 'RO', meal_BB: 'BB', meal_HB: 'HB', meal_FB: 'FB', meal_AI: 'AI', meal_UAI: 'UAI',
    meal_RO_title: 'Room only', meal_BB_title: 'Bed & breakfast', meal_HB_title: 'Half board',
    meal_FB_title: 'Full board', meal_AI_title: 'All inclusive', meal_UAI_title: 'Ultra all inclusive',
    meal_base: 'incl.',
    beach_front: 'Beach: first line',
    beach_dist: (m) => `Beach: ${m} m`,
    center_dist: (km) => `Centre: ${km} km`,
    price_total_label: 'Package total',
    price_breakdown: (h, f, m) => `Hotel ${h} + flight ${f} + meals ${m} ₸`,
    price_updating: 'Updating price…',
    explore_suites: 'Rooms & details',
    modal_flight_title: 'Round-trip flight (indicative)',
    modal_flex_title: 'Nearby dates (±3 days)',
    modal_flex_sub: 'Indicative prices',
    modal_rooms_title: 'Room categories',
    modal_categories: 'categories',
    modal_total_label: 'Package total for all guests:',
    modal_reserve_btn: 'Request booking',
    modal_highlights: 'Highlights',
    modal_considerations: 'Good to know',
    return_flight: 'Return flight',
    spec_beach: 'Beach', spec_board: 'Meal plan', spec_children: 'For children',
    spec_facilities: 'Facilities', spec_location: 'Location',
    location_text: (km, ap) => `${km} km to the centre · airport ${ap}`,
    room_selected: 'Selected rate',
    booking_eyebrow: 'BOOKING REQUEST',
    booking_title: 'Confirm your request',
    booking_label_name: 'Primary guest full name',
    booking_name_placeholder: 'Alexander Ivanov',
    booking_label_phone: 'WhatsApp / mobile phone (with country code)',
    booking_cta: 'Send request to a manager',
    booking_sending: 'Sending…',
    booking_success_title: 'Request received',
    booking_success_desc: 'A manager will contact you to confirm the tariff, seats and rooms. Nothing is booked or charged yet.',
    booking_success_ref: (id, total) => `Request #${id}. Indicative total: ${total}. A manager will contact you to confirm the tariff, seats and rooms. Nothing is booked or charged yet.`,
    booking_success_close: 'Close',
    booking_summary_room: 'Room',
    booking_summary_flight: 'Flight',
    booking_summary_total: 'Indicative total',
    booking_invalid_name: 'Please enter the guest name (at least 2 characters).',
    booking_invalid_phone: 'Please enter a valid phone number with country code.',
    session_reset_msg: 'Started a new itinerary. Tell me about your trip: destination, dates, party and budget.',
    legal_privacy: 'Privacy Policy', legal_terms: 'Terms of Service',
    privacy_h1: '1. What we collect',
    privacy_p1: 'The text of your chat messages, the trip parameters extracted from them, and — only if you submit a booking request — your name and phone number.',
    privacy_h2: '2. How it is used',
    privacy_p2: 'Data is used to select packages and to let a manager contact you about your request. If an AI provider is configured, chat messages are sent to that provider for parameter extraction. We do not sell personal data.',
    privacy_h3: '3. Cookies and storage',
    privacy_p3: 'One HttpOnly session cookie keeps your conversation; sessions expire after 24 hours. Your browser also stores your language choice. Booking requests are kept in a restricted-access database.',
    terms_h1: '1. Indicative estimates',
    terms_p1: 'Voyage AI selects packages from a demonstration catalog and shows an indicative price (flight + hotel + meals). Prices, seat and room availability are not guaranteed until a manager confirms them.',
    terms_h2: '2. Booking requests',
    terms_p2: 'Sending a request does not create a booking and does not charge you. A manager contacts you to confirm the tariff, availability and conditions before anything is booked.',
    terms_h3: '3. Assistant limits',
    terms_p3: 'The assistant may misread a request. Please check the dates, party and budget shown in the conversation and in each card before sending a request.',
  },

  ru: {
    new_itinerary: 'Новый маршрут',
    hero_eyebrow: 'ИНТЕЛЛЕКТУАЛЬНЫЙ ПОДБОР ТУРОВ',
    hero_title: 'Voyage AI.<br><span>Ваш помощник</span><br>по подбору туров',
    hero_desc: 'Интеллектуальный подбор туров · индикативный расчёт пакетной стоимости (актуализация тарифа менеджером при подтверждении).',
    hero_cta: 'Подобрать тур',
    stat_assistant: 'AI-ассистент',
    stat_resorts: 'Отелей в каталоге',
    stat_destinations: 'Направлений',
    stat_manager: 'Тариф подтверждает менеджер',
    section_intro_eyebrow: 'AI-АССИСТЕНТ VOYAGE AI',
    section_intro_title: 'Куда бы вы хотели отправиться?',
    section_intro_desc: 'Опишите поездку одним сообщением. Voyage AI определит даты, состав и бюджет, посчитает перелёт, номер и питание вместе и покажет только варианты в рамках бюджета.',
    panel_status: 'Voyage AI · извлечение параметров',
    panel_sub: 'Поиск на естественном языке',
    welcome_msg: 'Здравствуйте! Я ассистент Voyage AI. Куда хотите поехать, на сколько ночей, с каким составом гостей и бюджетом?',
    send_btn: 'Отправить',
    input_placeholder: 'Напр.: Один в Дубай из Астаны на 7 ночей, бюджет $3 500',
    bespoke_label: 'ВАША ПОДБОРКА',
    top5_heading: 'Персональные пакеты',
    awaiting: 'Ожидание запроса',
    analyzing: 'Анализируем запрос…',
    typing: 'Voyage AI думает…',
    empty_heading: 'Ваша подборка появится здесь',
    empty_sub: 'Отправьте сообщение выше или выберите пример поездки.',
    empty_budget: 'В рамках этого бюджета вариантов нет — минимальная сумма указана в сообщении ассистента.',
    empty_incomplete: 'Ассистенту нужно уточнить несколько деталей для поиска.',
    results_found: (n) => `Подобрано вариантов: ${n}`,
    indicative_note: 'Цены — индикативный расчёт пакета (перелёт + отель + питание). Итоговый тариф подтверждает менеджер при принятии заявки.',
    err_network: 'Нет связи с сервером. Проверьте подключение и повторите.',
    err_timeout: 'Запрос выполнялся слишком долго. Повторите, пожалуйста.',
    err_rate: 'Слишком много запросов. Подождите немного и повторите.',
    err_server: 'Ошибка на нашей стороне. Повторите, пожалуйста.',
    err_generic: 'Не удалось обработать запрос.',
    badge_best_value: 'Лучшая цена', badge_top_rated: 'Высший рейтинг', badge_beachfront: 'Первая линия',
    badge_family: 'Для семей', badge_ultra_luxury: 'Премиум', badge_city_stay: 'Городской отдых',
    badge_recommended: 'Рекомендуем',
    guests_adults: (n) => `взрослых: ${n}`,
    guests_children: (n) => `детей: ${n}`,
    flight_direct: 'Прямой рейс', flight_nonstop: 'без пересадок',
    flight_indicative: 'Индикативное расписание и тариф',
    flex_dates_label: 'Соседние даты вылета:',
    selected: 'Выбрано',
    meal_selector_label: 'Питание:',
    meal_RO_title: 'Без питания', meal_BB_title: 'Завтраки', meal_HB_title: 'Полупансион',
    meal_FB_title: 'Полный пансион', meal_AI_title: 'Всё включено', meal_UAI_title: 'Ультра всё включено',
    meal_base: 'вкл.',
    beach_front: 'Пляж: первая линия',
    beach_dist: (m) => `Пляж: ${m} м`,
    center_dist: (km) => `Центр: ${km} км`,
    price_total_label: 'Итого за пакет',
    price_breakdown: (h, f, m) => `Отель ${h} + перелёт ${f} + питание ${m} ₸`,
    price_updating: 'Пересчитываем цену…',
    explore_suites: 'Номера и детали',
    modal_flight_title: 'Перелёт туда и обратно (индикативно)',
    modal_flex_title: 'Соседние даты (±3 дня)',
    modal_flex_sub: 'Индикативные цены',
    modal_rooms_title: 'Категории номеров',
    modal_categories: 'категорий',
    modal_total_label: 'Итого за пакет на всех гостей:',
    modal_reserve_btn: 'Оставить заявку',
    modal_highlights: 'Особенности',
    modal_considerations: 'Стоит знать',
    return_flight: 'Обратный рейс',
    spec_beach: 'Пляж', spec_board: 'Питание', spec_children: 'Для детей',
    spec_facilities: 'Инфраструктура', spec_location: 'Расположение',
    location_text: (km, ap) => `${km} км до центра · аэропорт ${ap}`,
    room_selected: 'Выбранный тариф',
    booking_eyebrow: 'ЗАЯВКА НА БРОНИРОВАНИЕ',
    booking_title: 'Подтверждение заявки',
    booking_label_name: 'ФИО основного гостя',
    booking_name_placeholder: 'Александр Иванов',
    booking_label_phone: 'WhatsApp / номер телефона (с кодом страны)',
    booking_cta: 'Отправить заявку менеджеру',
    booking_sending: 'Отправляем…',
    booking_success_title: 'Заявка принята',
    booking_success_desc: 'Менеджер свяжется с вами для подтверждения тарифа, мест и номера. Пока ничего не забронировано и не оплачено.',
    booking_success_ref: (id, total) => `Заявка №${id}. Индикативная сумма: ${total}. Менеджер свяжется с вами для подтверждения тарифа, мест и номера. Пока ничего не забронировано и не оплачено.`,
    booking_success_close: 'Закрыть',
    booking_summary_room: 'Номер',
    booking_summary_flight: 'Рейс',
    booking_summary_total: 'Индикативная сумма',
    booking_invalid_name: 'Укажите имя гостя (не менее 2 символов).',
    booking_invalid_phone: 'Укажите корректный номер телефона с кодом страны.',
    session_reset_msg: 'Начали новый маршрут. Расскажите о поездке: направление, даты, состав и бюджет.',
    legal_privacy: 'Политика конфиденциальности', legal_terms: 'Пользовательское соглашение',
    privacy_h1: '1. Что мы собираем',
    privacy_p1: 'Текст ваших сообщений в чате, извлечённые из них параметры поездки и — только если вы отправляете заявку — имя и номер телефона.',
    privacy_h2: '2. Как используем',
    privacy_p2: 'Данные нужны для подбора пакетов и чтобы менеджер мог связаться с вами по заявке. Если подключён AI-провайдер, сообщения чата передаются ему для извлечения параметров. Персональные данные не продаются.',
    privacy_h3: '3. Cookie и хранение',
    privacy_p3: 'Одна HttpOnly-cookie хранит вашу беседу; сессии истекают через 24 часа. Браузер также хранит выбранный язык. Заявки хранятся в базе с ограниченным доступом.',
    terms_h1: '1. Индикативные расчёты',
    terms_p1: 'Voyage AI подбирает пакеты из демонстрационного каталога и показывает индикативную цену (перелёт + отель + питание). Цены, наличие мест и номеров не гарантируются, пока их не подтвердит менеджер.',
    terms_h2: '2. Заявки на бронирование',
    terms_p2: 'Отправка заявки не создаёт бронь и не списывает деньги. Менеджер свяжется с вами и подтвердит тариф, наличие и условия до любого бронирования.',
    terms_h3: '3. Ограничения ассистента',
    terms_p3: 'Ассистент может неверно понять запрос. Проверьте даты, состав и бюджет в диалоге и в каждой карточке перед отправкой заявки.',
  },

  kk: {
    new_itinerary: 'Жаңа маршрут',
    hero_eyebrow: 'ТУРДЫ ЖЕДЕЛ ТАҢДАУ',
    hero_title: 'Voyage AI.<br><span>Сапар пакетін</span><br>таңдау көмекшісі',
    hero_desc: 'Турларды ақылды таңдау · пакеттің индикативті бағасы (тарифті брондау кезінде менеджер нақтылайды).',
    hero_cta: 'Тур таңдау',
    stat_assistant: 'AI-көмекші',
    stat_resorts: 'Каталогтағы қонақ үйлер',
    stat_destinations: 'Бағыт',
    stat_manager: 'Тарифті менеджер растайды',
    section_intro_eyebrow: 'VOYAGE AI КӨМЕКШІСІ',
    section_intro_title: 'Қайда барғыңыз келеді?',
    section_intro_desc: 'Сапарды бір хабарламамен сипаттаңыз. Voyage AI күндерді, құрамды және бюджетті анықтап, ұшақ, бөлме және тамақты бірге есептейді.',
    panel_status: 'Voyage AI · параметрлерді анықтау',
    panel_sub: 'Табиғи тілде іздеу',
    welcome_msg: 'Сәлеметсіз бе! Мен Voyage AI көмекшісімін. Қайда, қанша түнге, қанша қонақпен және қандай бюджетпен барғыңыз келеді?',
    send_btn: 'Жіберу',
    input_placeholder: 'Мыс.: Астанадан Дубайға 7 түнге, бюджет $3 500',
    bespoke_label: 'СІЗДІҢ ТАҢДАУЫҢЫЗ',
    top5_heading: 'Жеке пакеттер',
    awaiting: 'Сұраныс күтілуде',
    analyzing: 'Сұранысты талдаудамыз…',
    typing: 'Voyage AI ойланып жатыр…',
    empty_heading: 'Таңдауыңыз осында шығады',
    empty_sub: 'Жоғарыда хабарлама жіберіңіз немесе мысалды таңдаңыз.',
    empty_budget: 'Бұл бюджетке сәйкес нұсқа жоқ — ең аз сома көмекшінің хабарламасында.',
    empty_incomplete: 'Іздеу үшін көмекшіге бірнеше мәліметті нақтылау керек.',
    results_found: (n) => `Таңдалған нұсқалар: ${n}`,
    err_network: 'Серверге қосылу мүмкін болмады. Байланысты тексеріп, қайталаңыз.',
    err_timeout: 'Сұраныс тым ұзақ орындалды. Қайталап көріңіз.',
    err_rate: 'Сұраныс тым көп. Сәл күтіп, қайталаңыз.',
    err_server: 'Біздің жақта қате болды. Қайталап көріңіз.',
    err_generic: 'Сұранысты өңдеу мүмкін болмады.',
    badge_best_value: 'Ең тиімді баға', badge_top_rated: 'Ең жоғары рейтинг', badge_beachfront: 'Бірінші линия',
    badge_family: 'Отбасыларға', badge_ultra_luxury: 'Премиум', badge_city_stay: 'Қалалық демалыс',
    badge_recommended: 'Ұсынамыз',
    guests_adults: (n) => `ересек: ${n}`,
    guests_children: (n) => `бала: ${n}`,
    flight_direct: 'Тікелей рейс', flight_nonstop: 'ауыстырусыз',
    flex_dates_label: 'Жақын ұшу күндері:',
    selected: 'Таңдалды',
    meal_selector_label: 'Тамақтану:',
    price_total_label: 'Пакет бойынша барлығы',
    explore_suites: 'Бөлмелер мен егжей',
    modal_reserve_btn: 'Өтінім қалдыру',
    booking_title: 'Өтінімді растау',
    booking_cta: 'Өтінімді менеджерге жіберу',
    booking_success_title: 'Өтінім қабылданды',
    booking_success_desc: 'Менеджер тарифті, орындар мен бөлмені растау үшін сізбен байланысады. Әзірге ештеңе брондалған жоқ және төленбеді.',
    booking_success_close: 'Жабу',
    room_selected: 'Таңдалған тариф',
    session_reset_msg: 'Жаңа маршрут басталды. Сапар туралы айтыңыз: бағыт, күндер, құрам және бюджет.',
    legal_privacy: 'Құпиялылық саясаты', legal_terms: 'Пайдаланушы келісімі',
  },
};

const AMENITY_TRANSLATIONS = {
  'Кондиционер': 'Climate control',
  'Сейф (бесплатно)': 'Digital safe (free)',
  'Wi-Fi': 'High-speed Wi-Fi',
  'Фен': 'Hairdryer',
  'Ванна / душ': 'Bath & Rain shower',
  'Ванна/душ': 'Bath & Rain shower',
  'ТВ': 'Smart TV',
  'Набор для чая/кофе': 'Tea/coffee set',
  'Балкон / терраса': 'Furnished balcony / terrace',
  'Балкон/терраса': 'Furnished balcony / terrace',
  'Мини-бар (платно)': 'Minibar (surcharge)',
  'Халаты и тапочки': 'Bathrobes & slippers',
  'Гарантированный вид на море': 'Guaranteed sea view',
  'Балкон с видом на море': 'Furnished sea-view balcony',
  'Две раздельные спальни': 'Two separate bedrooms',
  'Две ванные комнаты': 'Two en-suite bathrooms',
  'Детские стульчики / кроватка': 'Baby cot & highchairs',
  'Детский клуб без доплат': 'Kids club complimentary',
  'Гостиная зона': 'Dedicated living area',
  'Панорамный балкон': 'Panoramic balcony',
  'Ванна и тропический душ': 'Bathtub & rain shower',
  'Кофемашина': 'Espresso coffee machine',
  'Приоритетное заселение': 'Priority check-in',
  'Поздний выезд (при наличии)': 'Late check-out (subject to availability)',
};

function translateAmenity(text, isRu) {
  if (isRu || !text) return text;
  const trimmed = text.trim();
  return AMENITY_TRANSLATIONS[trimmed] || trimmed;
}

const ROOM_DESC_TRANSLATIONS = {
  'Стандартный номер с видом на сад или территорию отеля. Кондиционер, ванная комната, балкон.':
    'Standard room with garden or resort view. Air conditioning, private bathroom, furnished balcony.',
  'Улучшенный номер с прямым или частичным видом на море, балконом и ванной комнатой.':
    'Superior room with direct or partial sea view, private balcony, and en-suite bathroom.',
  'Семейный двухкомнатный номер: 2 спальни, 2 ванные комнаты, балкон, детский набор.':
    'Family two-bedroom suite: 2 bedrooms, 2 bathrooms, private balcony, complimentary kids welcome pack.',
  'Просторный полулюкс с отдельной гостиной зоной и панорамным балконом с видом на море.':
    'Spacious junior suite with dedicated living area and panoramic sea-view balcony.',
  'Пляжное бунгало в окружении пальм с прямым выходом к песчаному пляжу и лагуне.':
    'Beachfront bungalow surrounded by tropical palms with direct access to the sandy beach and lagoon.',
  'Вилла на сваях над бирюзовой лагуной с собственной террасой для загара и спуском в воду.':
    'Overwater villa perched over the turquoise lagoon with private sun deck and direct ocean staircase.',
  'Просторная пляжная вилла с 2 спальнями, открытой террасой и выходом на пляж.':
    'Two-bedroom beachfront villa with expansive sundeck and steps from the white sand beach.',
  'Премиальный водный павильон над лагуной с просторной террасой и панорамными видами.':
    'Presidential lagoon pavilion with expansive overwater deck and panoramic sunset views.',
  'Улучшенный номер с видом на город. Кондиционер, рабочий стол, сейф, ванная комната.':
    'Superior room with skyline city view. Climate control, work desk, electronic safe, en-suite bathroom.',
  'Делюкс с панорамным видом на море или залив, балконом и отдельной ванной.':
    'Deluxe room with panoramic sea or bay view, private balcony, and deep soaking tub.',
  'Семейный люкс с 2 отдельными спальнями, гостиной зоной и 2 ванными комнатами.':
    'Family two-bedroom suite with 2 bedrooms, dedicated lounge, and 2 en-suite bathrooms.',
  'Представительский люкс с панорамным видом, просторной гостиной и доступом в лаунж.':
    'Executive suite featuring panoramic city views, grand living room, and club lounge access.',
};

function getRoomDescription(room, isRu) {
  if (isRu || !room || !room.description) return room ? (room.description || '') : '';
  const trimmed = room.description.trim();
  return ROOM_DESC_TRANSLATIONS[trimmed] || trimmed;
}

function formatCapacity(cap, isRu) {
  if (!cap) return isRu ? '1–2 гостя' : 'Up to 2 Guests';
  if (isRu) {
    if (cap.toLowerCase().includes('гост')) return cap;
    if (cap === 'Up to 2 Guests') return '1–2 гостя';
    if (cap === 'Up to 4 Guests') return 'До 4 гостей';
    return cap;
  }
  const clean = cap.trim();
  if (clean.includes('1–2') || clean.includes('1-2') || clean.includes('1 - 2')) return 'Up to 2 Guests';
  if (clean.includes('1–3') || clean.includes('1-3') || clean.includes('2+1')) return 'Up to 3 Guests';
  if (clean.includes('2–4') || clean.includes('2-4') || clean.includes('До 4') || clean.includes('4')) return 'Up to 4 Guests';
  if (clean.includes('1 Гость') || clean.includes('1 гость')) return '1 Guest';
  return clean.replace(/Гостя|гостя|Гостей|гостей/gi, 'Guests').replace(/До/g, 'Up to');
}

function formatBedType(bed, isRu) {
  if (!bed) return isRu ? '1 большая двуспальная кровать' : '1 King Bed';
  if (isRu) return bed;
  const clean = bed.trim();
  if (clean.includes('1 King Bed или 2 Twin Beds')) return '1 King Bed or 2 Twin Beds';
  if (clean.includes('1 King Bed + 2 Twin Beds')) return '1 King Bed + 2 Twin Beds';
  if (clean.includes('1 King Bed (180x200)')) return '1 King Bed (180x200)';
  if (clean.includes('1 King Bed (200x200)')) return '1 King Bed (200x200)';
  if (clean.includes('1 Super King Bed (220x220)')) return '1 Super King Bed (220x220)';
  return clean;
}
