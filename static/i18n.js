/**
 * Lanvek AI — UI dictionaries (EN / RU / KK).
 * Missing KK keys fall back to RU, then EN (see `t()` in app.js).
 */
'use strict';

const TRANSLATIONS = {
  en: {
    new_itinerary: 'New itinerary',
    hero_eyebrow: 'INTELLIGENT TOUR SELECTION',
    hero_title: 'Lanvek AI<br><span>Your travel</span><br>package assistant',
    hero_desc: 'Intelligent tour selection · indicative package pricing (the tariff is confirmed by a manager at booking)',
    hero_cta: 'Start planning',
    stat_assistant: 'AI assistant',
    stat_resorts: 'Hotels in the catalog',
    stat_destinations: 'Destinations',
    stat_manager: 'Tariff confirmed by a manager',
    section_intro_eyebrow: 'LANVEK AI ASSISTANT',
    section_intro_title: 'Where shall we take you?',
    section_intro_desc: 'Describe your trip in one message. Lanvek AI extracts dates, party and budget, prices flights, rooms and meals together and shows only options that fit your budget.',
    panel_status: 'Lanvek AI · parameter extraction',
    panel_sub: 'Natural language search',
    examples_toggle: 'Example requests',
    welcome_msg: 'Hello! I am the Lanvek AI assistant. Where would you like to go, for how many nights, with how many guests and what budget?',
    send_btn: 'Send',
    input_placeholder: 'e.g. Solo escape to Dubai from Astana for 7 nights, $3,500 budget',
    bespoke_label: 'YOUR SELECTION',
    top5_heading: 'Tailored packages',
    awaiting: 'Awaiting your request',
    analyzing: 'Analyzing your request…',
    typing: 'Lanvek AI is thinking…',
    empty_heading: 'Your matches will appear here',
    empty_sub: 'Send a message above or pick one of the sample trips.',
    empty_budget: 'No option fits this budget yet — see the assistant message for the minimum amount.',
    empty_incomplete: 'The assistant needs a few more details to search.',
    results_found: (n) => `${n} matching packages`,
    results_hint: 'Your selection is ready \u2014 scroll down to choose a hotel and leave a request',
    view_results: 'View the selection',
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
    guests_adults_short: (n) => `${n} adult${n === 1 ? '' : 's'}`,
    guests_children_short: (n) => `${n} child${n === 1 ? '' : 'ren'}`,
    price_total_for: (g) => `Package total (${g})`,
    card_book_cta: 'Request booking',
    flight_direct: 'Direct flight', flight_nonstop: 'non-stop',
    flight_indicative: 'Indicative schedule & fare',
    flight_live_badge: 'Flight search · fare guide',
    flight_fresh: (m) => (m < 1 ? 'updated just now' : `updated ${m} min ago`),
    flight_transfers: (n) => `${n} ${n === 1 ? 'stop' : 'stops'}`,
    flex_dates_label: 'Nearby departure dates:',
    date_adjusted: (asked, got) => `No flights on ${asked}: the nearest departure is ${got}.`,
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
    modal_flight_title: 'Round-trip flight',
    modal_flex_title: 'Nearby dates (±3 days)',
    modal_flex_sub: 'Indicative prices',
    modal_rooms_title: 'Room categories',
    modal_categories: 'categories',
    modal_total_label: 'Package total for all guests:',
    modal_reserve_btn: 'Request booking',
    hotel_live_badge: 'Live hotel rate',
    hotel_check_hotellook: 'Check rooms on Hotellook',
    modal_highlights: 'Highlights',
    modal_considerations: 'Good to know',
    return_flight: 'Return flight',
    spec_beach: 'Beach', spec_board: 'Meal plan', spec_children: 'For children',
    spec_facilities: 'Facilities', spec_tags: 'Good for', spec_location: 'Location',
    location_text: (km, ap) => `${km} km to the centre · airport ${ap}`,
    room_selected: 'Selected rate',
    zoom_photo: 'Enlarge photo',
    session_expired: 'Your previous session has ended. Let us start a new search.',
    booking_eyebrow: 'BOOKING REQUEST',
    booking_title: 'Confirm your request',
    booking_label_name: 'Primary guest full name',
    booking_name_placeholder: 'Full name',
    booking_label_phone: 'WhatsApp / mobile phone (with country code)',
    booking_cta: 'Send request to a manager',
    booking_sending: 'Sending…',
    booking_success_title: 'Request received',
    booking_success_desc: 'A manager will contact you to confirm the tariff, seats and rooms. Nothing is booked or charged yet.',
    booking_success_ref: (total) => `Indicative total: ${total}. A manager will contact you to confirm the tariff, seats and rooms. Nothing is booked or charged yet.`,
    booking_success_close: 'Close',
    pp_open: 'Fill in contract details (optional)',
    pp_optional: 'Not required right now — if you like, you can send the details in advance for a faster contract.',
    pp_eyebrow: 'OPTIONAL · FOR THE CONTRACT',
    pp_title: 'Passport details',
    pp_hint: 'The manager uses these details to prepare the contract and the booking. Fill in only what you can now; you can skip this step.',
    pp_iin: 'Customer IIN (12 digits)',
    pp_city: 'City',
    pp_city_ph: 'Astana',
    pp_tourist: (n) => `Traveller ${n}`,
    pp_last_name: 'Surname (Latin, as in the passport)',
    pp_first_name: 'Given name (Latin)',
    pp_birth: 'Date of birth',
    pp_number: 'Passport number',
    pp_issue: 'Date of issue',
    pp_expiry: 'Valid until',
    pp_citizenship: 'Citizenship',
    pp_submit: 'Send passport details',
    pp_sending: 'Sending…',
    pp_done_title: 'Details received',
    pp_done_text: 'Thank you. The manager will prepare the contract and contact you.',
    pp_err_iin: 'The IIN must have 12 digits. Check the number.',
    pp_err_traveller: (n) => `Traveller ${n}: fill in surname, given name, birth date, passport number, issue and expiry dates.`,
    pp_err_date: (n) => `Traveller ${n}: enter dates as DD.MM.YYYY.`,
    pp_err_generic: 'Could not send the details. Please try again or tell the manager.',
    booking_comment_label: 'Wishes for the manager',
    booking_comment_ph: 'Anything we should know: meals, rooms, dates…',
    booking_comment_hint: 'Filled in from your chat with the assistant; you can edit it.',
    pp_duplicate_note: 'This request was already sent earlier. The manager has it and will contact you.',
    pp_resume: 'Request received. Not required right now — if you like, you can send the details in advance for a faster contract.',
    pp_close: 'Close the form',
    pp_cancel: 'Cancel',
    pp_confirm_title: 'Close the form?',
    pp_confirm_text: 'Unsaved passport details will be lost.',
    pp_confirm_stay: 'Keep filling in',
    pp_confirm_leave: 'Close without saving',
    pp_date_ph: 'DD.MM.YYYY',
    pp_citizenship_default: 'Kazakhstan',
    passport_notes_aria: 'Passport note (optional)',
    close_label: 'Close',
    booking_summary_room: 'Room',
    booking_summary_flight: 'Flight',
    booking_summary_total: 'Indicative total',
    booking_invalid_name: 'Please enter the guest name (at least 2 characters).',
    booking_invalid_phone: 'Please enter a valid phone number with country code, e.g. +7 708 325 25 20.',
    passport_label: 'Foreign passports',
    passport_yes: 'Valid for all (6+ months)',
    passport_no: 'Not for all / need to check',
    passport_unknown: 'Not sure yet',
    passport_notes_placeholder: 'e.g. passports valid to 2030, one is being issued',
    session_reset_msg: 'Started a new itinerary. Tell me about your trip: destination, dates, party and budget.',
    legal_privacy: 'Privacy Policy', legal_terms: 'Terms of Service',
    privacy_h1: '1. What we collect',
    privacy_p1: 'The text of your chat messages, the trip parameters extracted from them, and — only if you submit a booking request — your name and phone number.',
    privacy_h2: '2. How it is used',
    privacy_p2: 'Data is used to select packages and to let a manager contact you about your request. If an AI provider is configured, chat messages are sent to that provider for parameter extraction. We do not sell personal data.',
    privacy_h3: '3. Cookies and storage',
    privacy_p3: 'One HttpOnly session cookie keeps your conversation; sessions expire after 24 hours. Your browser also stores your language choice. Booking requests are kept in a restricted-access database.',
    terms_h1: '1. Indicative estimates',
    terms_p1: 'Lanvek AI selects packages from a demonstration catalog and shows an indicative price (flight + hotel + meals). Prices, seat and room availability are not guaranteed until a manager confirms them.',
    terms_h2: '2. Booking requests',
    terms_p2: 'Sending a request does not create a booking and does not charge you. A manager contacts you to confirm the tariff, availability and conditions before anything is booked.',
    terms_h3: '3. Assistant limits',
    terms_p3: 'The assistant may misread a request. Please check the dates, party and budget shown in the conversation and in each card before sending a request.',
  },

  ru: {
    new_itinerary: 'Новый маршрут',
    hero_eyebrow: 'ИНТЕЛЛЕКТУАЛЬНЫЙ ПОДБОР ТУРОВ',
    hero_title: 'Lanvek AI<br><span>Ваш помощник</span><br>по подбору туров',
    hero_desc: 'Интеллектуальный подбор туров · индикативный расчёт пакетной стоимости (актуализация тарифа менеджером при подтверждении)',
    hero_cta: 'Подобрать тур',
    stat_assistant: 'AI-ассистент',
    stat_resorts: 'Отелей в каталоге',
    stat_destinations: 'Направлений',
    stat_manager: 'Тариф подтверждает менеджер',
    section_intro_eyebrow: 'AI-АССИСТЕНТ LANVEK AI',
    section_intro_title: 'Куда бы вы хотели отправиться?',
    section_intro_desc: 'Опишите поездку одним сообщением. Lanvek AI определит даты, состав и бюджет, посчитает перелёт, номер и питание вместе и покажет только варианты в рамках бюджета.',
    panel_status: 'Lanvek AI · извлечение параметров',
    panel_sub: 'Поиск на естественном языке',
    examples_toggle: 'Примеры запросов',
    welcome_msg: 'Здравствуйте! Я ассистент Lanvek AI. Куда хотите поехать, на сколько ночей, с каким составом гостей и бюджетом?',
    send_btn: 'Отправить',
    input_placeholder: 'Напр.: Один в Дубай из Астаны на 7 ночей, бюджет $3 500',
    bespoke_label: 'ВАША ПОДБОРКА',
    top5_heading: 'Персональные пакеты',
    awaiting: 'Ожидание запроса',
    analyzing: 'Анализируем запрос…',
    typing: 'Lanvek AI думает…',
    empty_heading: 'Ваша подборка появится здесь',
    empty_sub: 'Отправьте сообщение выше или выберите пример поездки.',
    empty_budget: 'В рамках этого бюджета вариантов нет — минимальная сумма указана в сообщении ассистента.',
    empty_incomplete: 'Ассистенту нужно уточнить несколько деталей для поиска.',
    results_found: (n) => `Подобрано вариантов: ${n}`,
    results_hint: 'Подборка готова \u2014 прокрутите вниз, чтобы выбрать отель и оставить заявку',
    view_results: 'Смотреть подборку',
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
    guests_adults_short: (n) => `${n} взр.`,
    guests_children_short: (n) => `${n} дет.`,
    price_total_for: (g) => `Итого за пакет (${g})`,
    card_book_cta: 'Оставить заявку',
    flight_direct: 'Прямой рейс', flight_nonstop: 'без пересадок',
    flight_indicative: 'Индикативное расписание и тариф',
    flight_live_badge: 'Поиск рейсов · ориентир тарифа',
    flight_fresh: (m) => (m < 1 ? 'обновлено только что' : `обновлено ${m} мин назад`),
    flight_transfers: (n) => `${n} ${n === 1 ? 'пересадка' : (n < 5 ? 'пересадки' : 'пересадок')}`,
    flex_dates_label: 'Соседние даты вылета:',
    date_adjusted: (asked, got) => `На ${asked} рейсов нет: ближайший вылет ${got}.`,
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
    modal_flight_title: 'Перелёт туда и обратно',
    modal_flex_title: 'Соседние даты (±3 дня)',
    modal_flex_sub: 'Индикативные цены',
    modal_rooms_title: 'Категории номеров',
    modal_categories: 'категорий',
    modal_total_label: 'Итого за пакет на всех гостей:',
    modal_reserve_btn: 'Оставить заявку',
    hotel_live_badge: 'Живой тариф отеля',
    hotel_check_hotellook: 'Проверить номера на Hotellook',
    modal_highlights: 'Особенности',
    modal_considerations: 'Стоит знать',
    return_flight: 'Обратный рейс',
    spec_beach: 'Пляж', spec_board: 'Питание', spec_children: 'Для детей',
    spec_facilities: 'Инфраструктура', spec_tags: 'Подойдёт для', spec_location: 'Расположение',
    location_text: (km, ap) => `${km} км до центра · аэропорт ${ap}`,
    room_selected: 'Выбранный тариф',
    zoom_photo: 'Увеличить фото',
    session_expired: 'Предыдущая сессия завершилась. Начнём новый поиск.',
    booking_eyebrow: 'ЗАЯВКА НА БРОНИРОВАНИЕ',
    booking_title: 'Подтверждение заявки',
    booking_label_name: 'ФИО основного гостя',
    booking_name_placeholder: 'Имя и фамилия',
    booking_label_phone: 'WhatsApp / номер телефона (с кодом страны)',
    booking_cta: 'Отправить заявку менеджеру',
    booking_sending: 'Отправляем…',
    booking_success_title: 'Заявка принята',
    booking_success_desc: 'Менеджер свяжется с вами для подтверждения тарифа, мест и номера. Пока ничего не забронировано и не оплачено.',
    booking_success_ref: (total) => `Индикативная сумма: ${total}. Менеджер свяжется с вами для подтверждения тарифа, мест и номера. Пока ничего не забронировано и не оплачено.`,
    booking_success_close: 'Закрыть',
    pp_open: 'Заполнить данные для договора (по желанию)',
    pp_optional: 'Необязательно прямо сейчас — при желании вы можете заранее указать данные для быстрого оформления договора',
    pp_eyebrow: 'НЕОБЯЗАТЕЛЬНО · ДЛЯ ДОГОВОРА',
    pp_title: 'Паспортные данные',
    pp_hint: 'Менеджер использует эти данные для подготовки договора и бронирования. Заполните то, что есть сейчас, — шаг можно пропустить.',
    pp_iin: 'ИИН заказчика (12 цифр)',
    pp_city: 'Город',
    pp_city_ph: 'Астана',
    pp_tourist: (n) => `Турист ${n}`,
    pp_last_name: 'Фамилия (латиницей, как в паспорте)',
    pp_first_name: 'Имя (латиницей)',
    pp_birth: 'Дата рождения',
    pp_number: 'Номер паспорта',
    pp_issue: 'Дата выдачи',
    pp_expiry: 'Действителен до',
    pp_citizenship: 'Гражданство',
    pp_submit: 'Отправить паспортные данные',
    pp_sending: 'Отправляем…',
    pp_done_title: 'Данные получены',
    pp_done_text: 'Спасибо. Менеджер подготовит договор и свяжется с вами.',
    pp_err_iin: 'ИИН состоит из 12 цифр. Проверьте номер.',
    pp_err_traveller: (n) => `Турист ${n}: заполните фамилию, имя, дату рождения, номер паспорта, даты выдачи и окончания.`,
    pp_err_date: (n) => `Турист ${n}: даты вводите в формате ДД.ММ.ГГГГ.`,
    pp_err_generic: 'Не удалось отправить данные. Попробуйте ещё раз или сообщите менеджеру.',
    booking_comment_label: 'Пожелания менеджеру',
    booking_comment_ph: 'Что важно учесть: питание, номера, даты…',
    booking_comment_hint: 'Подставлено из вашего диалога с ассистентом — можно отредактировать.',
    pp_duplicate_note: 'Эта заявка уже была отправлена ранее. Менеджер её видит и свяжется с вами.',
    pp_resume: 'Заявка принята. Необязательно прямо сейчас — при желании вы можете заранее указать данные для быстрого оформления договора',
    pp_close: 'Закрыть форму',
    pp_cancel: 'Отмена',
    pp_confirm_title: 'Закрыть форму?',
    pp_confirm_text: 'Несохранённые данные паспортов будут потеряны.',
    pp_confirm_stay: 'Продолжить заполнение',
    pp_confirm_leave: 'Закрыть без сохранения',
    pp_date_ph: 'ДД.ММ.ГГГГ',
    pp_citizenship_default: 'Казахстан',
    passport_notes_aria: 'Примечание о паспортах (необязательно)',
    close_label: 'Закрыть',
    booking_summary_room: 'Номер',
    booking_summary_flight: 'Рейс',
    booking_summary_total: 'Индикативная сумма',
    booking_invalid_name: 'Укажите имя гостя (не менее 2 символов).',
    booking_invalid_phone: 'Введите корректный номер телефона с кодом страны, например +7 708 325 25 20',
    passport_label: 'Загранпаспорта',
    passport_yes: 'Есть у всех (срок ≥ 6 мес.)',
    passport_no: 'Не у всех / нужно проверить',
    passport_unknown: 'Пока не знаю',
    passport_notes_placeholder: 'паспорта до 2030, ребёнку оформляем',
    session_reset_msg: 'Начали новый маршрут. Расскажите о поездке: направление, даты, состав и бюджет.',
    legal_privacy: 'Политика конфиденциальности', legal_terms: 'Пользовательское соглашение',
    privacy_h1: '1. Что мы собираем',
    privacy_p1: 'Текст ваших сообщений в чате, извлечённые из них параметры поездки и — только если вы отправляете заявку — имя и номер телефона.',
    privacy_h2: '2. Как используем',
    privacy_p2: 'Данные нужны для подбора пакетов и чтобы менеджер мог связаться с вами по заявке. Если подключён AI-провайдер, сообщения чата передаются ему для извлечения параметров. Персональные данные не продаются.',
    privacy_h3: '3. Cookie и хранение',
    privacy_p3: 'Одна HttpOnly-cookie хранит вашу беседу; сессии истекают через 24 часа. Браузер также хранит выбранный язык. Заявки хранятся в базе с ограниченным доступом.',
    terms_h1: '1. Индикативные расчёты',
    terms_p1: 'Lanvek AI подбирает пакеты из демонстрационного каталога и показывает индикативную цену (перелёт + отель + питание). Цены, наличие мест и номеров не гарантируются, пока их не подтвердит менеджер.',
    terms_h2: '2. Заявки на бронирование',
    terms_p2: 'Отправка заявки не создаёт бронь и не списывает деньги. Менеджер свяжется с вами и подтвердит тариф, наличие и условия до любого бронирования.',
    terms_h3: '3. Ограничения ассистента',
    terms_p3: 'Ассистент может неверно понять запрос. Проверьте даты, состав и бюджет в диалоге и в каждой карточке перед отправкой заявки.',
  },

  kk: {
    new_itinerary: 'Жаңа маршрут',
    hero_eyebrow: 'ТУРДЫ ЖЕДЕЛ ТАҢДАУ',
    hero_title: 'Lanvek AI<br><span>Сапар пакетін</span><br>таңдау көмекшісі',
    hero_desc: 'Турларды ақылды таңдау · пакеттің индикативті бағасы (тарифті брондау кезінде менеджер нақтылайды)',
    hero_cta: 'Тур таңдау',
    stat_assistant: 'AI-көмекші',
    stat_resorts: 'Каталогтағы қонақ үйлер',
    stat_destinations: 'Бағыт',
    stat_manager: 'Тарифті менеджер растайды',
    section_intro_eyebrow: 'LANVEK AI КӨМЕКШІСІ',
    section_intro_title: 'Қайда барғыңыз келеді?',
    section_intro_desc: 'Сапарды бір хабарламамен сипаттаңыз. Lanvek AI күндерді, құрамды және бюджетті анықтап, ұшақ, бөлме және тамақты бірге есептейді.',
    panel_status: 'Lanvek AI · параметрлерді анықтау',
    panel_sub: 'Табиғи тілде іздеу',
    examples_toggle: 'Сұраныс мысалдары',
    welcome_msg: 'Сәлеметсіз бе! Мен Lanvek AI көмекшісімін. Қайда, қанша түнге, қанша қонақпен және қандай бюджетпен барғыңыз келеді?',
    send_btn: 'Жіберу',
    input_placeholder: 'Мыс.: Астанадан Дубайға 7 түнге, бюджет $3 500',
    bespoke_label: 'СІЗДІҢ ТАҢДАУЫҢЫЗ',
    top5_heading: 'Жеке пакеттер',
    awaiting: 'Сұраныс күтілуде',
    analyzing: 'Сұранысты талдаудамыз…',
    typing: 'Lanvek AI ойланып жатыр…',
    empty_heading: 'Таңдауыңыз осында шығады',
    empty_sub: 'Жоғарыда хабарлама жіберіңіз немесе мысалды таңдаңыз.',
    empty_budget: 'Бұл бюджетке сәйкес нұсқа жоқ — ең аз сома көмекшінің хабарламасында.',
    empty_incomplete: 'Іздеу үшін көмекшіге бірнеше мәліметті нақтылау керек.',
    results_found: (n) => `Таңдалған нұсқалар: ${n}`,
    results_hint: 'Таңдау дайын \u2014 қонақүйді таңдап, өтінім қалдыру үшін төмен айналдырыңыз',
    view_results: 'Таңдауды көру',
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
    guests_adults_short: (n) => `${n} ер.`,
    guests_children_short: (n) => `${n} бала`,
    price_total_for: (g) => `Пакет бойынша барлығы (${g})`,
    card_book_cta: 'Өтінім қалдыру',
    flight_direct: 'Тікелей рейс', flight_nonstop: 'ауыстырусыз',
    flex_dates_label: 'Жақын ұшу күндері:',
    date_adjusted: (asked, got) => `${asked} күні рейс жоқ: ең жақын ұшу ${got}.`,
    selected: 'Таңдалды',
    meal_selector_label: 'Тамақтану:',
    price_total_label: 'Пакет бойынша барлығы',
    explore_suites: 'Бөлмелер мен егжей',
    modal_reserve_btn: 'Өтінім қалдыру',
    hotel_live_badge: 'Қонақүйдің нақты тарифі',
    hotel_check_hotellook: 'Hotellook-та бөлмелерді тексеру',
    booking_title: 'Өтінімді растау',
    booking_cta: 'Өтінімді менеджерге жіберу',
    booking_success_title: 'Өтінім қабылданды',
    booking_success_desc: 'Менеджер тарифті, орындар мен бөлмені растау үшін сізбен байланысады. Әзірге ештеңе брондалған жоқ және төленбеді.',
    booking_success_ref: (total) => `Индикативті сома: ${total}. Менеджер тарифті, орындар мен бөлмені растау үшін сізбен байланысады. Әзірге ештеңе брондалған жоқ және төленбеді.`,
    booking_success_close: 'Жабу',
    pp_open: 'Шарт үшін деректерді толтыру (қалауыңызша)',
    pp_optional: 'Қазір міндетті емес — қаласаңыз, шартты жылдам рәсімдеу үшін деректерді алдын ала көрсете аласыз',
    pp_resume: 'Өтінім қабылданды. Қазір міндетті емес — қаласаңыз, шартты жылдам рәсімдеу үшін деректерді алдын ала көрсете аласыз',
    passport_label: 'Шетелдік төлқұжаттар',
    passport_yes: 'Бәрінде бар (мерзімі ≥ 6 ай)',
    passport_no: 'Бәрінде емес / тексеру керек',
    passport_unknown: 'Әзірге білмеймін',
    passport_notes_placeholder: 'мысалы, төлқұжат 2030 жылға дейін, балаға рәсімдеп жатырмыз',
    indicative_note: 'Бағалар — пакеттің индикативті есебі (ұшақ + қонақ үй + тамақ). Түпкілікті тарифті менеджер өтінімді қабылдау кезінде растайды.',
    flight_indicative: 'Индикативті кесте мен тариф',
    flight_live_badge: 'Рейстерді іздеу · тариф бағдары',
    flight_fresh: (m) => (m < 1 ? 'жаңа ғана жаңартылды' : `${m} мин бұрын жаңартылды`),
    flight_transfers: (n) => `${n} ауысу`,
    meal_RO_title: 'Тамақсыз',
    meal_BB_title: 'Таңғы ас',
    meal_HB_title: 'Жартылай пансион',
    meal_FB_title: 'Толық пансион',
    meal_AI_title: 'Барлығы кіреді',
    meal_UAI_title: 'Ультра барлығы кіреді',
    meal_base: 'кіреді',
    beach_front: 'Жағажай: бірінші линия',
    beach_dist: (m) => `Жағажай: ${m} м`,
    center_dist: (km) => `Орталық: ${km} км`,
    price_breakdown: (h, f, m) => `Қонақ үй ${h} + ұшақ ${f} + тамақ ${m} ₸`,
    price_updating: 'Баға қайта есептелуде…',
    modal_flight_title: 'Барып-қайту рейсі',
    modal_flex_title: 'Жақын күндер (±3 күн)',
    modal_flex_sub: 'Индикативті бағалар',
    modal_rooms_title: 'Бөлме санаттары',
    modal_categories: 'санат',
    modal_total_label: 'Барлық қонаққа пакет бойынша жиыны:',
    modal_highlights: 'Ерекшеліктері',
    modal_considerations: 'Білуге тұрарлық',
    return_flight: 'Қайту рейсі',
    spec_beach: 'Жағажай',
    spec_board: 'Тамақтану',
    spec_children: 'Балаларға',
    spec_facilities: 'Инфрақұрылым', spec_tags: 'Қолайлы',
    spec_location: 'Орналасуы',
    location_text: (km, ap) => `орталыққа дейін ${km} км · әуежай ${ap}`,
    booking_eyebrow: 'БРОНДАУҒА ӨТІНІМ',
    booking_label_name: 'Негізгі қонақтың аты-жөні',
    booking_name_placeholder: 'Аты-жөніңіз',
    booking_label_phone: 'WhatsApp / телефон нөмірі (ел кодымен)',
    booking_sending: 'Жіберілуде…',
    pp_eyebrow: 'МІНДЕТТІ ЕМЕС · ШАРТ ҮШІН',
    pp_title: 'Төлқұжат деректері',
    pp_hint: 'Менеджер бұл деректерді шарт пен брондауды дайындау үшін пайдаланады. Қазір бар деректерді ғана толтырыңыз — бұл қадамды өткізіп жіберуге болады.',
    pp_iin: 'Тапсырыс берушінің ЖСН (12 сан)',
    pp_city: 'Қала',
    pp_city_ph: 'Астана',
    pp_tourist: (n) => `Турист ${n}`,
    pp_last_name: 'Тегі (латынша)',
    pp_first_name: 'Аты (латынша)',
    pp_birth: 'Туған күні',
    pp_number: 'Төлқұжат нөмірі',
    pp_issue: 'Берілген күні',
    pp_expiry: 'Жарамдылық мерзімі',
    pp_citizenship: 'Азаматтығы',
    pp_date_ph: 'КК.АА.ЖЖЖЖ',
    pp_citizenship_default: 'Қазақстан',
    pp_submit: 'Төлқұжат деректерін жіберу',
    pp_sending: 'Жіберілуде…',
    pp_done_title: 'Деректер қабылданды',
    pp_done_text: 'Рақмет. Менеджер шартты дайындап, сізбен байланысады.',
    pp_err_iin: 'ЖСН 12 саннан тұрады. Нөмірді тексеріңіз.',
    pp_err_traveller: (n) => `Турист ${n}: тегін, атын, туған күнін, төлқұжат нөмірін, берілген және аяқталу күндерін толтырыңыз.`,
    pp_err_date: (n) => `Турист ${n}: күндерді КК.АА.ЖЖЖЖ форматында енгізіңіз.`,
    pp_err_generic: 'Деректерді жіберу мүмкін болмады. Қайталап көріңіз немесе менеджерге хабарлаңыз.',
    booking_comment_label: 'Менеджерге тілектер',
    booking_comment_ph: 'Нені ескеру керек: тамақ, бөлмелер, күндер…',
    booking_comment_hint: 'Көмекшімен жазысқан чатыңыздан толтырылды — өңдеуге болады.',
    pp_duplicate_note: 'Бұл өтінім бұрын жіберілген. Менеджер оны көріп отыр және сізбен байланысады.',
    pp_close: 'Форманы жабу',
    pp_cancel: 'Бас тарту',
    pp_confirm_title: 'Форманы жабасыз ба?',
    pp_confirm_text: 'Сақталмаған төлқұжат деректері жоғалады.',
    pp_confirm_stay: 'Толтыруды жалғастыру',
    pp_confirm_leave: 'Сақтамай жабу',
    booking_summary_room: 'Бөлме',
    booking_summary_flight: 'Ұшақ рейсі',
    booking_summary_total: 'Индикативті сома',
    booking_invalid_name: 'Қонақтың атын көрсетіңіз (кемінде 2 таңба).',
    booking_invalid_phone: 'Ел коды бар дұрыс телефон нөмірін енгізіңіз, мысалы +7 708 325 25 20.',
    passport_notes_aria: 'Төлқұжат туралы ескертпе (міндетті емес)',
    close_label: 'Жабу',
    privacy_h1: '1. Нені жинаймыз',
    privacy_p1: 'Чаттағы хабарламаларыңыздың мәтіні, олардан алынған сапар параметрлері және — өтінім жіберсеңіз ғана — аты мен телефон нөмірі.',
    privacy_h2: '2. Қалай пайдаланамыз',
    privacy_p2: 'Деректер пакеттерді таңдау және менеджердің өтінім бойынша сізбен байланысуы үшін қажет. AI-провайдер қосылған болса, чат хабарламалары параметрлерді алу үшін соған беріледі. Жеке деректер сатылмайды.',
    privacy_h3: '3. Cookie және сақтау',
    privacy_p3: 'Бір HttpOnly-cookie әңгімеңізді сақтайды; сессия 24 сағаттан кейін аяқталады. Браузер сонымен қатар таңдалған тілді сақтайды. Өтінімдер қолжетімділігі шектеулі базада сақталады.',
    terms_h1: '1. Индикативті есептер',
    terms_p1: 'Lanvek AI пакеттерді демонстрациялық каталогтан таңдап, индикативті баға (ұшақ + қонақ үй + тамақ) көрсетеді. Бағалар, орындар мен бөлмелердің бар болуы менеджер растағанша кепілделмейді.',
    terms_h2: '2. Брондау өтінімдері',
    terms_p2: 'Өтінім жіберу брондауды жасамайды және ақшаны есептен шығармайды. Менеджер кез келген брондаудан бұрын сізбен байланысып, тарифті, бос орындарды және шарттарды растайды.',
    terms_h3: '3. Көмекшінің шектеулері',
    terms_p3: 'Көмекші сұранысты қате түсінуі мүмкін. Өтінім жібермес бұрын чаттағы және әр карточкадағы күндерді, құрамды және бюджетті тексеріңіз.',
    room_selected: 'Таңдалған тариф',
    zoom_photo: 'Фотоны үлкейту',
    session_expired: 'Алдыңғы сессия аяқталды. Жаңа іздеуді бастайық.',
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
  'Дополнительная кровать (по запросу)': 'Extra bed on request',
};

const AMENITY_KK = {
  'Кондиционер': 'Кондиционер',
  'Сейф (бесплатно)': 'Сейф (тегін)',
  'Wi-Fi': 'Wi-Fi',
  'Фен': 'Шаш кептіргіш',
  'Ванна / душ': 'Ванна / душ',
  'Ванна/душ': 'Ванна / душ',
  'ТВ': 'Теледидар',
  'Набор для чая/кофе': 'Шай/кофе жиынтығы',
  'Балкон / терраса': 'Балкон / террасса',
  'Балкон/терраса': 'Балкон / террасса',
  'Мини-бар (платно)': 'Мини-бар (ақылы)',
  'Халаты и тапочки': 'Халат пен тәпішке',
  'Гарантированный вид на море': 'Теңіз көрінісіне кепілдік',
  'Балкон с видом на море': 'Теңізге қараған балкон',
  'Две раздельные спальни': 'Екі бөлек жатын бөлме',
  'Две ванные комнаты': 'Екі жуынатын бөлме',
  'Детские стульчики / кроватка': 'Балаларға арналған орындық / төсек',
  'Детский клуб без доплат': 'Балалар клубы қосымша ақысыз',
  'Гостиная зона': 'Қонақ бөлмесі аймағы',
  'Панорамный балкон': 'Панорамалық балкон',
  'Ванна и тропический душ': 'Ванна және тропикалық душ',
  'Кофемашина': 'Кофе машинасы',
  'Приоритетное заселение': 'Басымдықпен орналастыру',
  'Поздний выезд (при наличии)': 'Кеш шығу (мүмкіндік болса)',
  'Дополнительная кровать (по запросу)': 'Қосымша керует (сұраныс бойынша)',
};

// `lang` is 'en' | 'ru' | 'kk'. The catalogue stores Russian source text; English and Kazakh are looked up here and
// the source text is the last-resort fallback.
function translateAmenity(text, lang) {
  if (!text || lang === 'ru') return text;
  const trimmed = text.trim();
  const table = lang === 'kk' ? AMENITY_KK : AMENITY_TRANSLATIONS;
  return table[trimmed] || trimmed;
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
  'Классический номер: кровать king-size или две раздельные, рабочий стол, ванная комната, кондиционер.':
    'Classic room: a king-size bed or two single beds, a work desk, a private bathroom and air conditioning.',
  'Улучшенный номер большей площади: зона отдыха, сейф, мини-бар, ванная комната с душем или ванной.':
    'Superior room with more space: a seating area, a safe, a minibar and an en-suite bathroom with a shower or bath.',
  'Номер делюкс с просторной ванной комнатой, зоной отдыха и набором для чая и кофе; этаж выше, тише.':
    'Deluxe room with a spacious bathroom, a seating area and a tea and coffee set; a higher, quieter floor.',
  'Полулюкс с отдельной гостиной зоной; подходит семье с ребёнком — дополнительная кровать по запросу.':
    'Junior suite with a separate living area; suits a family with a child — an extra bed is available on request.',
};

const ROOM_DESC_KK = {
  'Стандартный номер с видом на сад или территорию отеля. Кондиционер, ванная комната, балкон.':
    'Бақ немесе қонақ үй аумағына қараған стандартты нөмір. Кондиционер, жеке жуынатын бөлме, балкон.',
  'Улучшенный номер с прямым или частичным видом на море, балконом и ванной комнатой.':
    'Теңізге тікелей немесе ішінара қараған, балконы мен жеке жуынатын бөлмесі бар жайлы нөмір.',
  'Семейный двухкомнатный номер: 2 спальни, 2 ванные комнаты, балкон, детский набор.':
    'Екі бөлмелі отбасылық нөмір: 2 жатын бөлме, 2 жуынатын бөлме, балкон және балаларға арналған жиынтық.',
  'Просторный полулюкс с отдельной гостиной зоной и панорамным балконом с видом на море.':
    'Бөлек қонақ бөлмесі аймағы мен теңізге қараған панорамалық балконы бар кең жартылай люкс.',
  'Пляжное бунгало в окружении пальм с прямым выходом к песчаному пляжу и лагуне.':
    'Пальмалармен қоршалған, құмды жағажай мен лагунаға тікелей шығатын жағажай бунгалосы.',
  'Вилла на сваях над бирюзовой лагуной с собственной террасой для загара и спуском в воду.':
    'Көгілдір лагунаның үстіндегі қазықтарға тұрғызылған, күн ванналарына арналған жеке террассасы бар және суға түсетін баспалдағы бар вилла.',
  'Просторная пляжная вилла с 2 спальнями, открытой террасой и выходом на пляж.':
    '2 жатын бөлмесі, ашық террассасы және жағажайға шығуы бар кең жағажай вилласы.',
  'Премиальный водный павильон над лагуной с просторной террасой и панорамными видами.':
    'Лагунаның үстіндегі, кең террассасы мен панорамалық көрінісі бар премиум су павильоны.',
  'Улучшенный номер с видом на город. Кондиционер, рабочий стол, сейф, ванная комната.':
    'Қалаға қараған жайлы нөмір. Кондиционер, жұмыс үстелі, сейф, жеке жуынатын бөлме.',
  'Делюкс с панорамным видом на море или залив, балконом и отдельной ванной.':
    'Теңізге немесе шығанаққа панорамалық көрінісі, балконы және бөлек ваннасы бар делюкс.',
  'Семейный люкс с 2 отдельными спальнями, гостиной зоной и 2 ванными комнатами.':
    '2 бөлек жатын бөлмесі, қонақ бөлмесі аймағы және 2 жуынатын бөлмесі бар отбасылық люкс.',
  'Представительский люкс с панорамным видом, просторной гостиной и доступом в лаунж.':
    'Панорамалық көрінісі, кең қонақ бөлмесі және лаунжға кіру мүмкіндігі бар бизнес-люкс.',
  'Классический номер: кровать king-size или две раздельные, рабочий стол, ванная комната, кондиционер.':
    'Классикалық нөмір: king-size керует немесе екі бөлек керует, жұмыс үстелі, жеке жуынатын бөлме, кондиционер.',
  'Улучшенный номер большей площади: зона отдыха, сейф, мини-бар, ванная комната с душем или ванной.':
    'Ауданы үлкенірек жайлы нөмір: демалыс аймағы, сейф, мини-бар, душы немесе ваннасы бар жуынатын бөлме.',
  'Номер делюкс с просторной ванной комнатой, зоной отдыха и набором для чая и кофе; этаж выше, тише.':
    'Кең жуынатын бөлмесі, демалыс аймағы және шай мен кофе жиынтығы бар делюкс нөмір; жоғарырақ, тынышырақ қабат.',
  'Полулюкс с отдельной гостиной зоной; подходит семье с ребёнком — дополнительная кровать по запросу.':
    'Бөлек қонақ бөлмесі аймағы бар жартылай люкс; баласы бар отбасыға лайық — қосымша керует сұраныс бойынша.',
};

const ROOM_NAME_KK = {
  'Standard Room': 'Стандартты нөмір',
  'Superior Sea View': 'Жайлы нөмір, теңіз көрінісімен',
  'Family Suite': 'Отбасылық люкс',
  'Junior Suite Sea View': 'Жартылай люкс, теңіз көрінісімен',
  'Beach Bungalow': 'Жағажай бунгалосы',
  'Overwater Villa': 'Су үстіндегі вилла',
  'Two-Bedroom Beach Villa': 'Екі жатын бөлмелі жағажай вилласы',
  'Presidential Lagoon Pavilion': 'Лагуна үстіндегі президенттік павильон',
  'Superior City View': 'Жайлы нөмір, қала көрінісімен',
  'Deluxe Sea View': 'Делюкс, теңіз көрінісімен',
  'Family Two-Bedroom Suite': 'Екі жатын бөлмелі отбасылық люкс',
  'Executive Suite': 'Бизнес-люкс',
  'Classic Room': 'Классикалық нөмір',
  'Superior Room': 'Жайлы нөмір',
  'Deluxe Room': 'Делюкс нөмір',
  'Junior Suite': 'Жартылай люкс',
};

function getRoomName(room, lang) {
  if (!room) return '';
  return (lang === 'kk' && ROOM_NAME_KK[room.name]) || room.name;
}

function getRoomDescription(room, lang) {
  if (!room || !room.description) return room ? (room.description || '') : '';
  if (lang === 'ru') return room.description;
  const trimmed = room.description.trim();
  return (lang === 'kk' ? ROOM_DESC_KK : ROOM_DESC_TRANSLATIONS)[trimmed] || trimmed;
}

function formatCapacity(cap, lang) {
  if (lang === 'kk') {
    if (!cap) return '1–2 қонақ';
    const c = cap.trim();
    const m = /(\d)\s*[–-]\s*(\d)/.exec(c);
    if (m) return `${m[1]}–${m[2]} қонақ`;
    const up = /(\d)/.exec(c);
    if (/до|up to/i.test(c) && up) return `${up[1]} қонаққа дейін`;
    if (up) return `${up[1]} қонақ`;
    return c;
  }
  const isRu = lang === 'ru';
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

function formatBedType(bed, lang) {
  if (lang === 'kk') {
    const c = (bed || '1 King Bed').trim();
    return c
      .replace('1 Super King Bed', '1 суперкөлемді төсек')
      .replace(/1 King Bed/g, '1 үлкен екі кісілік төсек')
      .replace(/2 Twin Beds/g, '2 бөлек төсек')
      .replace(/\s+(или|or)\s+/, ' немесе ');
  }
  const isRu = lang === 'ru';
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

// Hotel-level texts the catalogue stores in English (country/resort, amenity names) and flight strings.
const COUNTRY_KK = {
  Turkey: 'Түркия', Egypt: 'Мысыр', UAE: 'БАӘ', Thailand: 'Тайланд', Maldives: 'Мальдив аралдары', Vietnam: 'Вьетнам',
  Georgia: 'Грузия', 'Sri Lanka': 'Шри-Ланка', Indonesia: 'Индонезия', Spain: 'Испания',
  Argentina: 'Аргентина', Italy: 'Италия', France: 'Франция', Greece: 'Грекия', Czechia: 'Чехия', Hungary: 'Венгрия',
  Cyprus: 'Кипр', Germany: 'Германия', Austria: 'Австрия', Montenegro: 'Черногория', Europe: 'Еуропа',
};
const RESORT_KK = {
  'Antalya / Belek': 'Анталия / Белек', 'Sharm El Sheikh': 'Шарм-эль-Шейх', Dubai: 'Дубай', Phuket: 'Пхукет',
  'North Malé Atoll': 'Мале солтүстік атоллы', 'Da Nang': 'Дананг', 'Batumi & Black Sea': 'Батуми және Қара теңіз',
  'Bentota & Galle': 'Бентота және Галле', Bali: 'Бали', 'Barcelona Coast': 'Барселона жағалауы',
  'Buenos Aires': 'Буэнос-Айрес', Iguazu: 'Игуасу', 'Costa Brava': 'Коста-Брава', Rome: 'Рим', Rimini: 'Римини',
  Paris: 'Париж', Nice: 'Ницца', Crete: 'Крит', Rhodes: 'Родос', Prague: 'Прага', Budapest: 'Будапешт',
  'Ayia Napa': 'Айя-Напа', Limassol: 'Лимассол', Munich: 'Мюнхен', Berlin: 'Берлин', Vienna: 'Вена',
  Budva: 'Будва', Becici: 'Бечичи', Kotor: 'Котор', 'Phu Quoc': 'Фукуок',
};
const CITY_KK = {
  Astana: 'Астана', Almaty: 'Алматы', Shymkent: 'Шымкент', Aktau: 'Ақтау', Aktobe: 'Ақтөбе', Karaganda: 'Қарағанды',
  Antalya: 'Анталия', 'Sharm El Sheikh': 'Шарм-эль-Шейх', Dubai: 'Дубай', Phuket: 'Пхукет', 'Malé': 'Мале',
  'Da Nang': 'Дананг', Batumi: 'Батуми', Colombo: 'Коломбо', 'Bali (Denpasar)': 'Бали (Денпасар)', Barcelona: 'Барселона',
  'Buenos Aires': 'Буэнос-Айрес', Rome: 'Рим', Paris: 'Париж', Heraklion: 'Ираклион', Prague: 'Прага', Budapest: 'Будапешт',
  Larnaca: 'Ларнака', Munich: 'Мюнхен', Berlin: 'Берлин', Vienna: 'Вена', Nice: 'Ницца', Rimini: 'Римини', Rhodes: 'Родос',
  Tivat: 'Тиват', 'Phu Quoc': 'Фукуок',
};
const AMENITY_KK_HOTEL = {
  'Private Beach': 'Жеке жағажай', 'Sandy Beach': 'Құмды жағажай', 'Beachfront (First Line)': 'Бірінші жағалау сызығы',
  'High-speed Wi-Fi': 'Жылдам Wi-Fi', 'Aqua Park': 'Аквапарк', 'Kids Club': 'Балалар клубы', 'All-Inclusive': 'Бәрі қосылған',
};


// Hotel tags are stored in Russian; English and Kazakh come from here (Russian is the fallback).
const TAG_EN = {
  'пляжный отдых': 'beach holiday', 'экскурсии': 'sightseeing', 'семейный': 'family', 'романтика': 'romantic',
  'центр города': 'city centre', 'всё включено': 'all inclusive', 'спа': 'spa', 'виза Шенген': 'Schengen visa',
  'безвиз до 30 дней': 'visa-free up to 30 days', 'виза на Кипр': 'Cyprus visa', 'роскошный отдых': 'luxury',
  'тихий курорт': 'quiet resort', 'бюджетнее': 'budget-friendly', 'танго': 'tango', 'природа': 'nature',
  'водопады Игуасу': 'Iguazú Falls', 'тур по городу': 'city tour', 'Лазурный берег': 'French Riviera',
  'Эйфелева башня': 'Eiffel Tower', 'термальные ванны': 'thermal baths', 'молодёжный': 'for young travellers',
  'деловой': 'business', 'шопинг': 'shopping',
};
const TAG_KK = {
  'пляжный отдых': 'жағажай демалысы', 'экскурсии': 'экскурсиялар', 'семейный': 'отбасылық', 'романтика': 'романтика',
  'центр города': 'қала орталығы', 'всё включено': 'бәрі қосылған', 'спа': 'спа', 'виза Шенген': 'Шенген визасы',
  'безвиз до 30 дней': '30 күнге дейін визасыз', 'виза на Кипр': 'Кипр визасы', 'роскошный отдых': 'сәнді демалыс',
  'тихий курорт': 'тыныш курорт', 'бюджетнее': 'үнемді', 'танго': 'танго', 'природа': 'табиғат',
  'водопады Игуасу': 'Игуасу сарқырамалары', 'тур по городу': 'қала турі', 'Лазурный берег': 'Лазурлы жағалау',
  'Эйфелева башня': 'Эйфель мұнарасы', 'термальные ванны': 'термалды ванналар', 'молодёжный': 'жастарға',
  'деловой': 'іскерлік', 'шопинг': 'шопинг',
};
function localTag(tag, lang) { return (lang === 'kk' ? TAG_KK[tag] : lang === 'en' ? TAG_EN[tag] : null) || tag; }

function localCity(name, lang) { return (lang === 'kk' && CITY_KK[name]) || name; }
function localCountryCity(h, lang) {
  if (lang !== 'kk') return h.country_city;
  return `${COUNTRY_KK[h.country] || h.country}, ${RESORT_KK[h.resort] || h.resort}`;
}
function localHotelAmenity(a, lang) { return (lang === 'kk' && AMENITY_KK_HOTEL[a]) || a; }
