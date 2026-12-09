/* Lanvek AI — manager CRM. All text from the API is escaped; no inline handlers (strict CSP). */
(() => {
  'use strict';

  const $ = (sel, root = document) => root.querySelector(sel);
  const esc = (v) => String(v ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const icon = (name, cls = 'icon') => `<svg class="${cls}" aria-hidden="true" focusable="false"><use href="#${name}"/></svg>`;
  const nf = new Intl.NumberFormat('ru-RU');
  const money = (n) => `${nf.format(Math.round(Number(n) || 0)).replace(/ | /g, ' ')} ₸`;
  const usd = (n) => `$${nf.format(Math.round(Number(n) || 0))}`;
  const ruDate = (iso) => { const p = String(iso || '').slice(0, 10).split('-'); return p.length === 3 ? `${p[2]}.${p[1]}.${p[0]}` : String(iso || ''); };
  const ruDateTime = (s) => {
    if (!s) return '';
    const d = new Date(String(s).includes('T') ? s : `${String(s).replace(' ', 'T')}Z`);
    return Number.isNaN(d.getTime()) ? String(s) : d.toLocaleString('ru-RU', { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' });
  };

  const STATUSES = [
    { id: 'new', label: 'Новая' },
    { id: 'in_progress', label: 'В работе' },
    { id: 'booked', label: 'Забронировано' },
    { id: 'rejected', label: 'Отказ' },
  ];
  const GRADES = [{ id: 'hot', label: 'Hot' }, { id: 'warm', label: 'Warm' }, { id: 'cold', label: 'Cold' }];
  const IATA = { Astana: 'NQZ', Almaty: 'ALA', Shymkent: 'CIT', Aktau: 'SCO', Aktobe: 'AKX', Karaganda: 'KGF' };
  const statusLabel = (id) => (STATUSES.find((s) => s.id === id) || STATUSES[0]).label;

  const state = { leads: [], stats: null, status: 'all', grade: 'all', q: '', hotels: [], hotelQ: '', rates: null, loadedCatalog: false, operators: [], agency: null, openAgent: new Set(), docs: {}, openChat: new Set(), chats: {}, sessions: [], chatFilter: 'all', chatQ: '', loadedChats: false, openSess: new Set() };

  // ── WhatsApp hand-off ─────────────────────────────────────────────────────
  // The API hands out https://wa.me/<digits>?text=<encoded> (it opens the desktop app on a laptop). On a computer the manager
  // chooses where the chat opens: WhatsApp Web in the browser (default) or the installed app; phones always use api.whatsapp.com.
  const WA_KEY = 'lanvek_wa_mode';
  const WA_RX = /^https:\/\/wa\.me\/(\d{5,15})(?:\?text=(.*))?$/;
  const isMobileDevice = () => /Android|iPhone|iPad|iPod/i.test(navigator.userAgent || '') || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
  function waMode() { try { return localStorage.getItem(WA_KEY) === 'app' ? 'app' : 'web'; } catch (_) { return 'web'; } }
  function setWaMode(mode) { try { localStorage.setItem(WA_KEY, mode); } catch (_) { /* private mode: the choice lasts until reload */ } waModeNow = mode; }
  let waModeNow = waMode();
  function waHref(serverUrl) {
    const m = WA_RX.exec(String(serverUrl || ''));
    if (!m) return serverUrl;
    const tail = m[2] ? `&text=${m[2]}` : '';
    if (isMobileDevice()) return `https://api.whatsapp.com/send?phone=${m[1]}${tail}`;
    return waModeNow === 'app' ? serverUrl : `https://web.whatsapp.com/send?phone=${m[1]}${tail}`;
  }
  const waLink = (serverUrl) => `href="${esc(waHref(serverUrl))}" data-wa="${esc(serverUrl)}"`;
  function applyWaLinks() { document.querySelectorAll('a[data-wa]').forEach((a) => { a.href = waHref(a.dataset.wa); }); }
  function syncWaToggle() {
    const box = $('#wa-mode');
    if (!box) return;
    box.hidden = isMobileDevice();
    box.querySelectorAll('[data-wa-mode]').forEach((b) => { const on = b.dataset.waMode === waModeNow; b.classList.toggle('active', on); b.setAttribute('aria-checked', String(on)); b.tabIndex = on ? 0 : -1; });
  }
  $('#wa-mode').addEventListener('click', (e) => {
    const b = e.target.closest('[data-wa-mode]');
    if (!b) return;
    setWaMode(b.dataset.waMode === 'app' ? 'app' : 'web');
    syncWaToggle(); applyWaLinks();
  });
  syncWaToggle();

  // ── API ──────────────────────────────────────────────────────────────────
  class ApiError extends Error { constructor(status, message) { super(message); this.status = status; } }
  async function api(path, { method = 'GET', body } = {}) {
    const raw = typeof Blob !== 'undefined' && body instanceof Blob;          // a file: sent as is, the server reads its real type
    const res = await fetch(path, {
      method, credentials: 'same-origin',
      headers: body === undefined ? undefined : { 'Content-Type': raw ? 'application/octet-stream' : 'application/json' },
      body: body === undefined ? undefined : (raw ? body : JSON.stringify(body)),
    });
    let data = null;
    try { data = await res.json(); } catch (_) { /* empty body */ }
    if (res.status === 401 && path !== '/api/admin/login') { showLogin(); throw new ApiError(401, 'Требуется вход'); }
    if (!res.ok) {
      const detail = data && (data.message || (data.errors && data.errors[0] && data.errors[0].message));
      throw new ApiError(res.status, detail || 'Не удалось выполнить запрос');
    }
    return data;
  }

  let toastTimer = null;
  function toast(text, isError = false) {
    const el = $('#toast');
    el.textContent = text;
    el.className = `toast${isError ? ' error' : ''}`;
    el.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { el.hidden = true; }, 3200);
  }
  const fail = (err) => { if (err.status !== 401) toast(err.message || 'Ошибка', true); };

  // ── views ────────────────────────────────────────────────────────────────
  function showLogin() {
    $('#app-view').hidden = true;
    $('#login-view').hidden = false;
    $('#login-password').value = '';
  }
  function showApp() {
    $('#login-view').hidden = true;
    $('#app-view').hidden = false;
  }

  $('#login-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const err = $('#login-error');
    const btn = $('#login-submit');
    err.hidden = true;
    btn.disabled = true;
    try {
      await api('/api/admin/login', { method: 'POST', body: { password: $('#login-password').value } });
      showApp();
      await loadLeads();
    } catch (ex) {
      err.textContent = ex.status === 401 ? 'Неверный пароль.' : ex.status === 429 ? 'Слишком много попыток. Попробуйте позже.' : ex.status === 503 ? 'Панель не настроена: на сервере не задан ADMIN_PASSWORD.' : (ex.message || 'Ошибка входа');
      err.hidden = false;
    } finally { btn.disabled = false; }
  });

  $('#logout-btn').addEventListener('click', async () => {
    try { await api('/api/admin/logout', { method: 'POST', body: {} }); } catch (_) { /* ignore */ }
    showLogin();
  });

  // tabs
  document.querySelectorAll('.tab').forEach((tab) => tab.addEventListener('click', () => {
    document.querySelectorAll('.tab').forEach((t) => { const on = t === tab; t.classList.toggle('active', on); t.setAttribute('aria-selected', String(on)); });
    const name = tab.dataset.tab;
    $('#panel-leads').hidden = name !== 'leads';
    $('#panel-catalog').hidden = name !== 'catalog';
    $('#panel-chats').hidden = name !== 'chats';
    if (name === 'catalog' && !state.loadedCatalog) loadCatalog();
    if (name === 'chats') loadSessions();
  }));

  // ── custom dropdown ──────────────────────────────────────────────────────
  function closeMenus(except) {
    document.querySelectorAll('.dd.open').forEach((dd) => {
      if (dd === except) return;
      dd.classList.remove('open');
      const btn = $('.dd-btn', dd); if (btn) btn.setAttribute('aria-expanded', 'false');
      const menu = $('.dd-menu', dd); if (menu) menu.hidden = true;
    });
  }
  document.addEventListener('click', (e) => { if (!e.target.closest('.dd')) closeMenus(); });
  document.addEventListener('keydown', (e) => { if (e.key === 'Escape') closeMenus(); });

  const statusDropdown = (lead) => `
    <div class="dd" data-lead="${lead.id}">
      <button class="dd-btn" type="button" aria-haspopup="listbox" aria-expanded="false" data-dd-toggle>
        <span class="dd-label"><span class="dot dot-${esc(lead.status)}"></span> ${esc(statusLabel(lead.status))}</span>${icon('i-chevron')}
      </button>
      <div class="dd-menu" role="listbox" hidden>
        ${STATUSES.map((s) => `<button class="dd-item" type="button" role="option" aria-selected="${s.id === lead.status}" data-status="${s.id}"><span class="dot dot-${s.id}"></span>${esc(s.label)}</button>`).join('')}
      </div>
    </div>`;

  // ── leads ────────────────────────────────────────────────────────────────
  async function loadLeads() {
    try {
      const data = await api('/api/admin/leads');
      state.leads = data.leads; state.stats = data.stats; state.operators = data.operators || [];
      renderKpis(); renderFilters(); renderLeads();
    } catch (ex) { fail(ex); }
  }

  function renderKpis() {
    const s = state.stats || {};
    const card = (label, value, sub, dot) => `<div class="card kpi"><span class="kpi-label">${dot ? `<span class="kpi-dot" style="background:${dot}"></span>` : ''}${esc(label)}</span><span class="kpi-value">${esc(value)}</span><span class="kpi-sub">${esc(sub)}</span></div>`;
    $('#kpis').innerHTML = [
      card('Новые', s.new_count ?? 0, `Всего заявок: ${s.total ?? 0}`, '#0284c7'),
      card('В работе', s.in_progress_count ?? 0, `Hot-лидов: ${s.hot_count ?? 0}`, '#d97706'),
      card('Забронировано', s.booked_count ?? 0, `Отказов: ${s.rejected_count ?? 0}`, '#059669'),
      card('Общий оборот', money(s.total_budget_kzt), `Забронировано: ${money(s.booked_budget_kzt)}`, null),
    ].join('');
  }

  function renderFilters() {
    const s = state.stats || {};
    const counts = { all: s.total ?? 0, new: s.new_count ?? 0, in_progress: s.in_progress_count ?? 0, booked: s.booked_count ?? 0, rejected: s.rejected_count ?? 0 };
    const labels = { all: 'Все', new: 'Новые', in_progress: 'В работе', booked: 'Забронировано', rejected: 'Отказ' };
    $('#filter-status').innerHTML = Object.keys(labels).map((id) => `<button class="pill${state.status === id ? ' active' : ''}" type="button" data-status-filter="${id}" aria-pressed="${state.status === id}">${labels[id]}<span class="count">${counts[id]}</span></button>`).join('');
    $('#filter-grade').innerHTML = [{ id: 'all', label: 'Все' }, ...GRADES].map((g) => `<button class="pill${state.grade === g.id ? ' active' : ''}" type="button" data-grade-filter="${g.id}" aria-pressed="${state.grade === g.id}">${g.label}</button>`).join('');
  }

  $('#filter-status').addEventListener('click', (e) => { const b = e.target.closest('[data-status-filter]'); if (b) { state.status = b.dataset.statusFilter; renderFilters(); renderLeads(); } });
  $('#filter-grade').addEventListener('click', (e) => { const b = e.target.closest('[data-grade-filter]'); if (b) { state.grade = b.dataset.gradeFilter; renderFilters(); renderLeads(); } });
  $('#lead-search').addEventListener('input', (e) => { state.q = e.target.value.trim().toLowerCase(); renderLeads(); });

  function visibleLeads() {
    const q = state.q; const qDigits = q.replace(/\D/g, '');
    return state.leads.filter((l) => {
      if (state.status !== 'all' && l.status !== state.status) return false;
      if (state.grade !== 'all' && l.lead_grade !== state.grade) return false;
      if (!q) return true;
      const hay = [l.client_name, l.departure_city, IATA[l.departure_city], l.destination, l.hotel_name].join(' ').toLowerCase();
      return hay.includes(q) || (qDigits.length >= 3 && String(l.phone_digits || '').includes(qDigits));
    });
  }

  const phoneText = (l) => (window.AltolitePhone && l.phone_digits ? window.AltolitePhone.display(l.phone_digits) : l.phone);
  const fact = (ic, label, value, sub = '') => `<div class="fact"><dt>${icon(ic)}${esc(label)}</dt><dd>${value}${sub ? `<small>${sub}</small>` : ''}</dd></div>`;

  function leadHtml(l) {
    const city = `${esc(l.departure_city)} <small>(${esc(IATA[l.departure_city] || '—')})</small>`;
    const guests = `${l.adults} взр.${l.children ? ` + ${l.children} дет.` : ''}`;
    const ages = (l.children_ages || []).length ? `возраст: ${l.children_ages.map(esc).join(', ')}` : '';
    return `
      <article class="card lead" data-id="${l.id}">
        <div class="lead-top">
          <div class="lead-who">
            <div class="lead-name">${esc(l.client_name)} <span class="chip chip-${esc(l.lead_grade)}">${esc((l.lead_grade || 'warm').toUpperCase())}</span></div>
            <div class="lead-contact">
              <a href="tel:+${esc(l.phone_digits)}">${icon('i-phone')}${esc(phoneText(l))}</a>
              <span>Вылет: ${city}</span>
            </div>
            <div class="lead-meta">Заявка № ${l.id} · ${esc(ruDateTime(l.created_at))}${l.updated_at ? ` · изменена ${esc(ruDateTime(l.updated_at))}` : ''}</div>
          </div>
          ${statusDropdown(l)}
        </div>
        <dl class="facts">
          ${fact('i-hotel', 'Отель', esc(l.hotel_name), esc(l.destination))}
          ${fact('i-calendar', 'Даты', `${esc(ruDate(l.check_in))} – ${esc(ruDate(l.check_out))}`, `${l.nights} ноч.`)}
          ${fact('i-users', 'Туристы', esc(guests), esc(ages))}
          ${fact('i-hotel', 'Питание', esc(l.meal_label || l.meal_plan), esc(l.room_name || ''))}
          ${fact('i-plane', 'Перелёт', esc(l.flight_info || '—'))}
          ${fact('i-check', 'Сумма', `<span class="price">${esc(money(l.total_price_kzt))}</span>`, esc(usd(l.total_price_usd)))}
        </dl>
        ${l.passport_warning ? `<div class="alert">${icon('i-alert')}<span>Загранпаспорт действует меньше 6 месяцев после возвращения${l.passport_notes ? ` — ${esc(l.passport_notes)}` : ''}. Нужно уточнить документы.</span></div>` : ''}
        ${l.comment ? `<div class="comment"><b>Комментарий клиента:</b> ${esc(l.comment)}</div>` : ''}
        ${agentHtml(l)}
        ${chatSectionHtml(l)}
        <div class="note-block">
          <label class="field"><span class="field-label">Заметка менеджера</span>
            <textarea maxlength="2000" data-note placeholder="Например: созвонились, ждём ответ по датам">${esc(l.manager_note || '')}</textarea></label>
        </div>
        <div class="lead-actions">
          <a class="btn btn-wa grow" ${waLink(l.whatsapp_url)} target="_blank" rel="noopener noreferrer">${icon('i-wa')}<span>Открыть в WhatsApp</span></a>
          <button class="btn btn-primary grow" type="button" data-save-note>Сохранить заметку</button>
          <button class="btn btn-danger" type="button" data-delete>${icon('i-trash')}<span>Удалить</span></button>
        </div>
      </article>`;
  }

  function renderLeads() {
    const items = visibleLeads();
    $('#leads-list').innerHTML = items.length ? items.map(leadHtml).join('')
      : `<div class="card empty">${state.leads.length ? 'По выбранным фильтрам заявок нет.' : 'Заявок пока нет. Они появятся здесь, как только клиент отправит форму на сайте.'}</div>`;
  }

  function applyLeadUpdate(lead, stats) {
    const i = state.leads.findIndex((l) => l.id === lead.id);
    if (i >= 0) state.leads[i] = lead;
    if (stats) state.stats = stats;
    renderKpis(); renderFilters();
  }

  $('#leads-list').addEventListener('click', async (e) => {
    const card = e.target.closest('.lead'); if (!card) return;
    const id = Number(card.dataset.id);
    const toggle = e.target.closest('[data-dd-toggle]');
    if (toggle) {
      const dd = toggle.closest('.dd'); const open = !dd.classList.contains('open');
      closeMenus(open ? dd : undefined);
      dd.classList.toggle('open', open); toggle.setAttribute('aria-expanded', String(open)); $('.dd-menu', dd).hidden = !open;
      return;
    }
    const item = e.target.closest('[data-status]');
    if (item && item.closest('.dd-menu')) {
      closeMenus();
      try {
        const res = await api(`/api/admin/leads/${id}`, { method: 'PATCH', body: { status: item.dataset.status } });
        applyLeadUpdate(res.lead, res.stats);
        if (visibleLeads().some((l) => l.id === id)) {          // still matches the filter: touch only the dropdown, keep typed notes
          const dd = $('.dd', card); dd.outerHTML = statusDropdown(res.lead);
        } else { card.remove(); if (!$('#leads-list .lead')) renderLeads(); }
        toast(`Статус: ${statusLabel(res.lead.status)}`);
      } catch (ex) { fail(ex); }
      return;
    }
    if (e.target.closest('[data-save-note]')) {
      const btn = e.target.closest('[data-save-note]');
      const note = $('[data-note]', card).value;
      btn.disabled = true;
      try {
        const res = await api(`/api/admin/leads/${id}`, { method: 'PATCH', body: { manager_note: note } });
        applyLeadUpdate(res.lead, res.stats);
        toast('Заметка сохранена');
      } catch (ex) { fail(ex); } finally { btn.disabled = false; }
      return;
    }
    const del = e.target.closest('[data-delete]');
    if (del) {
      if (!del.classList.contains('confirm')) {            // two-step delete, no native confirm()
        del.classList.add('confirm'); del.querySelector('span').textContent = 'Точно удалить?';
        setTimeout(() => { del.classList.remove('confirm'); const s = del.querySelector('span'); if (s) s.textContent = 'Удалить'; }, 4000);
        return;
      }
      try {
        const res = await api(`/api/admin/leads/${id}`, { method: 'DELETE' });
        state.leads = state.leads.filter((l) => l.id !== id); state.stats = res.stats;
        renderKpis(); renderFilters(); renderLeads(); toast('Заявка удалена');
      } catch (ex) { fail(ex); }
    }
  });


  // ── agent cabinet: operator, tourists, passport scans, contract ─────────
  const AGENT_LABELS = { last_name: 'Фамилия (латиницей)', first_name: 'Имя (латиницей)', birth_date: 'Дата рождения', passport_number: '№ паспорта', passport_issue_date: 'Дата выдачи', passport_expiry_date: 'Действителен до', citizenship: 'Гражданство' };
  const TOURIST_FIELDS = Object.keys(AGENT_LABELS);
  const DATE_FIELDS = ['birth_date', 'passport_issue_date', 'passport_expiry_date'];
  const fileSize = (n) => (n >= 1048576 ? `${(n / 1048576).toFixed(1)} МБ` : `${Math.max(1, Math.round(n / 1024))} КБ`);

  function maskDate(value) {                       // 17051990 -> 17.05.1990
    const d = String(value).replace(/\D/g, '').slice(0, 8);
    return [d.slice(0, 2), d.slice(2, 4), d.slice(4, 8)].filter(Boolean).join('.');
  }
  const isoToRu = (iso) => (/^\d{4}-\d{2}-\d{2}$/.test(iso || '') ? `${iso.slice(8, 10)}.${iso.slice(5, 7)}.${iso.slice(0, 4)}` : (iso || ''));

  const operatorDropdown = (l) => {
    const current = state.operators.find((o) => o.name === l.tour_operator);
    return `
      <div class="dd op-dd" data-lead="${l.id}">
        <button class="dd-btn" type="button" aria-haspopup="listbox" aria-expanded="false" data-dd-toggle>
          <span class="dd-label">${current ? esc(current.name) : '<span class="muted">Выберите туроператора</span>'}</span>${icon('i-chevron')}
        </button>
        <div class="dd-menu" role="listbox" hidden>
          ${state.operators.map((o) => `<button class="dd-item" type="button" role="option" aria-selected="${o.name === l.tour_operator}" data-op="${esc(o.name)}">${esc(o.name)}</button>`).join('')}
        </div>
      </div>`;
  };

  function licenseLine(l) {
    const op = state.operators.find((o) => o.name === l.tour_operator);
    if (!op) return '<p class="op-license muted">Туроператор не выбран — в договоре останутся прочерки.</p>';
    const legal = op.legal_name ? esc(op.legal_name) : '<em>юрлицо не указано</em>';
    return op.license_missing
      ? `<p class="op-license warn">${icon('i-alert')}<span>${legal}. Лицензия не заполнена — внесите номер и дату в справочнике (вкладка «Курсы валют и каталог отелей»), иначе в договоре будут прочерки.</span></p>`
      : `<p class="op-license ok">${icon('i-check')}<span>${legal}. Государственная лицензия ${esc(op.license_text)} — подставится в договор.</span></p>`;
  }

  function touristRow(t = {}, n = 1) {
    const cells = TOURIST_FIELDS.map((f) => {
      const value = DATE_FIELDS.includes(f) ? isoToRu(t[f]) : (t[f] ?? (f === 'citizenship' ? 'Казахстан' : ''));
      const attrs = DATE_FIELDS.includes(f) ? 'inputmode="numeric" maxlength="10" placeholder="ДД.ММ.ГГГГ" data-date' : (f === 'passport_number' ? 'maxlength="12" autocapitalize="characters"' : 'maxlength="60"');
      return `<label class="field"><span class="field-label">${AGENT_LABELS[f]}</span><input data-t="${f}" value="${esc(value)}" autocomplete="off" ${attrs}></label>`;
    }).join('');
    return `<div class="tourist-row"><div class="tourist-head"><b data-tn>Турист ${n}</b><button class="btn btn-ghost btn-sm" type="button" data-t-remove>${icon('i-trash')}<span>Убрать</span></button></div><div class="tourist-grid">${cells}</div></div>`;
  }

  function docItem(l, d) {
    const isImage = ['image/jpeg', 'image/png', 'image/webp'].includes(d.mime_type);
    const url = `/api/admin/leads/${l.id}/documents/${d.id}`;
    return `<div class="doc-item" data-doc="${d.id}">
      <a class="doc-thumb" href="${url}" target="_blank" rel="noopener" aria-label="Открыть ${esc(d.filename)}">${isImage ? `<img loading="lazy" alt="" src="${url}">` : icon('i-file')}</a>
      <div class="doc-meta"><a href="${url}" target="_blank" rel="noopener">${esc(d.filename)}</a><small>${esc(fileSize(d.size_bytes))} · ${esc(ruDateTime(d.uploaded_at))}</small></div>
      <button class="btn btn-ghost btn-sm" type="button" data-doc-delete aria-label="Удалить файл">${icon('i-trash')}</button></div>`;
  }

  function agentHtml(l) {
    const open = state.openAgent.has(l.id);
    const warnNames = (l.passport_expiry_warnings || []);
    const summary = [l.tour_operator || 'без туроператора', `туристов: ${(l.tourists || []).length}`, `файлов: ${l.documents_count || 0}`].join(' · ');
    return `
      <section class="agent${open ? ' open' : ''}" data-agent>
        <button class="agent-toggle" type="button" aria-expanded="${open}" data-agent-toggle>
          <span class="agent-title">${icon('i-file')}<b>Кабинет турагента</b><small>${esc(summary)} · № ${esc(l.contract_number || '—')}</small></span>${icon('i-chevron')}
        </button>
        <div class="agent-body" ${open ? '' : 'hidden'}>
          <div class="agent-grid">
            <div class="field"><span class="field-label">Туроператор</span>${operatorDropdown(l)}</div>
            <label class="field"><span class="field-label">№ брони у туроператора</span><input data-ref maxlength="80" value="${esc(l.operator_booking_ref || '')}" autocomplete="off" placeholder="Например: KMP-12345"></label>
          </div>
          <div data-license>${licenseLine(l)}</div>
          <div class="agent-grid">
            <label class="field"><span class="field-label">ИИН заказчика</span><input data-iin inputmode="numeric" maxlength="14" value="${esc(l.customer_iin || '')}" autocomplete="off" placeholder="12 цифр"></label>
            <label class="field"><span class="field-label">Город заказчика</span><input data-city maxlength="60" value="${esc(l.customer_address || '')}" autocomplete="off" placeholder="Астана"></label>
          </div>
          <h4>Туристы и паспорта</h4>
          ${warnNames.length ? `<div class="alert">${icon('i-alert')}<span>Паспорт действует меньше 6 месяцев после возвращения: ${esc(warnNames.join(', '))}.</span></div>` : ''}
          <div class="tourists" data-tourists>${(l.tourists || []).map((t, i) => touristRow(t, i + 1)).join('')}</div>
          <div class="agent-actions">
            <button class="btn btn-ghost" type="button" data-t-add>${icon('i-plus')}<span>Добавить туриста</span></button>
            <button class="btn btn-primary" type="button" data-agent-save>Сохранить данные</button>
            <button class="btn btn-ghost" type="button" data-copy-booking>${icon('i-copy')}<span>Копировать данные для брони</span></button>
          </div>
          <div class="docs" data-docs>${open && state.docs[l.id] ? state.docs[l.id].map((d) => docItem(l, d)).join('') : ''}</div>
          <div class="agent-actions">
            <label class="btn btn-ghost upload-btn">${icon('i-upload')}<span>Загрузить сканы паспортов</span><input type="file" accept="image/*,application/pdf,.pdf,.heic" multiple hidden data-upload></label>
            <a class="btn btn-ghost" href="/api/admin/leads/${l.id}/export-zip" download>${icon('i-download')}<span>Скачать паспорта (.zip)</span></a>
          </div>
          <h4>Договор и отправка</h4>
          <div class="agent-actions">
            <a class="btn btn-primary" href="/api/admin/leads/${l.id}/contract.docx" download data-contract>${icon('i-download')}<span>Скачать договор (.docx)</span></a>
            <a class="btn btn-wa" ${waLink(l.contract_whatsapp_url)} target="_blank" rel="noopener noreferrer" data-contract-wa>${icon('i-wa')}<span>Отправить в WhatsApp</span></a>
          </div>
          <p class="muted small">Договор № ${esc(l.contract_number || '—')}. «Отправить в WhatsApp» открывает чат с готовым текстом и скачивает файл договора: прикрепите его в чате.</p>
        </div>
      </section>`;
  }

  function collectAgent(card) {
    const tourists = [...card.querySelectorAll('.tourist-row')].map((row) => Object.fromEntries(TOURIST_FIELDS.map((f) => [f, $(`[data-t="${f}"]`, row).value.trim()])));
    return {
      operator_booking_ref: $('[data-ref]', card).value.trim(), customer_iin: $('[data-iin]', card).value.trim(),
      customer_address: $('[data-city]', card).value.trim(), tourists,
    };
  }

  async function loadDocs(id, card) {
    try {
      const res = await api(`/api/admin/leads/${id}/documents`);
      state.docs[id] = res.documents;
      const lead = state.leads.find((x) => x.id === id);
      lead.documents_count = res.documents.length;
      const box = $('[data-docs]', card); if (box) box.innerHTML = res.documents.map((d) => docItem(lead, d)).join('');
      const small = $('.agent-title small', card); if (small) small.textContent = agentSummary(lead);
    } catch (ex) { fail(ex); }
  }
  const agentSummary = (l) => `${[l.tour_operator || 'без туроператора', `туристов: ${(l.tourists || []).length}`, `файлов: ${l.documents_count || 0}`].join(' · ')} · № ${l.contract_number || '—'}`;

  async function copyText(text) {
    try { await navigator.clipboard.writeText(text); return true; } catch (_) { /* fall back below */ }
    const ta = document.createElement('textarea'); ta.value = text; ta.setAttribute('readonly', ''); ta.style.cssText = 'position:fixed;opacity:0;top:0';
    document.body.appendChild(ta); ta.select(); let ok = false;
    try { ok = document.execCommand('copy'); } catch (_) { ok = false; }
    ta.remove(); return ok;
  }

  function replaceLead(card, lead, stats) {
    applyLeadUpdate(lead, stats);
    const wasOpen = state.openAgent.has(lead.id);
    const agent = $('[data-agent]', card);
    if (agent) { agent.outerHTML = agentHtml(lead); if (wasOpen) loadDocs(lead.id, card); }
  }

  $('#leads-list').addEventListener('click', async (e) => {
    const card = e.target.closest('.lead'); if (!card) return;
    const id = Number(card.dataset.id);
    const lead = state.leads.find((x) => x.id === id); if (!lead) return;

    if (e.target.closest('[data-agent-toggle]')) {
      const open = !state.openAgent.has(id);
      open ? state.openAgent.add(id) : state.openAgent.delete(id);
      const section = $('[data-agent]', card); section.classList.toggle('open', open);
      $('[data-agent-toggle]', card).setAttribute('aria-expanded', String(open)); $('.agent-body', card).hidden = !open;
      if (open) loadDocs(id, card);
      return;
    }
    const opItem = e.target.closest('[data-op]');
    if (opItem) {
      closeMenus();
      try {
        const res = await api(`/api/admin/leads/${id}`, { method: 'PATCH', body: { tour_operator: opItem.dataset.op } });
        Object.assign(lead, res.lead); const dd = $('.op-dd', card); dd.outerHTML = operatorDropdown(res.lead);
        $('[data-license]', card).innerHTML = licenseLine(res.lead); $('.agent-title small', card).textContent = agentSummary(res.lead);
        toast(`Туроператор: ${opItem.dataset.op}`);
      } catch (ex) { fail(ex); }
      return;
    }
    if (e.target.closest('[data-t-add]')) {
      const box = $('[data-tourists]', card); const n = box.children.length;
      if (n >= 12) { toast('Не больше 12 туристов', true); return; }
      box.insertAdjacentHTML('beforeend', touristRow({}, n + 1)); return;
    }
    if (e.target.closest('[data-t-remove]')) {
      e.target.closest('.tourist-row').remove();
      card.querySelectorAll('[data-tn]').forEach((b, i) => { b.textContent = `Турист ${i + 1}`; });
      return;
    }
    const save = e.target.closest('[data-agent-save]');
    if (save) {
      save.disabled = true;
      try {
        const res = await api(`/api/admin/leads/${id}`, { method: 'PATCH', body: collectAgent(card) });
        replaceLead(card, res.lead, res.stats); toast('Данные заявки сохранены');
      } catch (ex) { fail(ex); } finally { save.disabled = false; }
      return;
    }
    if (e.target.closest('[data-copy-booking]')) {
      toast((await copyText(lead.booking_text)) ? 'Данные для брони скопированы' : 'Не удалось скопировать', false); return;
    }
    const delDoc = e.target.closest('[data-doc-delete]');
    if (delDoc) {
      if (!delDoc.classList.contains('confirm')) { delDoc.classList.add('confirm'); delDoc.insertAdjacentHTML('beforeend', '<span>Удалить?</span>'); setTimeout(() => { delDoc.classList.remove('confirm'); const sp = delDoc.querySelector('span'); if (sp) sp.remove(); }, 4000); return; }
      const docId = Number(delDoc.closest('[data-doc]').dataset.doc);
      try { await api(`/api/admin/leads/${id}/documents/${docId}`, { method: 'DELETE' }); await loadDocs(id, card); toast('Файл удалён'); } catch (ex) { fail(ex); }
      return;
    }
    if (e.target.closest('[data-contract-wa]')) {            // the chat opens through the link; the contract file downloads alongside
      const a = document.createElement('a'); a.href = `/api/admin/leads/${id}/contract.docx`; a.download = ''; document.body.appendChild(a); a.click(); a.remove();
      toast('Договор скачан — прикрепите файл в чате WhatsApp');
    }
  });

  $('#leads-list').addEventListener('input', (e) => {
    if (e.target.matches('[data-date]')) e.target.value = maskDate(e.target.value);
  });

  $('#leads-list').addEventListener('change', async (e) => {
    const input = e.target.closest('[data-upload]'); if (!input) return;
    const card = e.target.closest('.lead'); const id = Number(card.dataset.id);
    const files = [...input.files]; input.value = '';
    let done = 0;
    for (const file of files) {
      try {
        await api(`/api/admin/leads/${id}/documents?filename=${encodeURIComponent(file.name)}&doc_type=passport`, { method: 'POST', body: file });
        done += 1;
      } catch (ex) { fail(ex); }
    }
    if (done) { toast(done === 1 ? 'Файл загружен' : `Загружено файлов: ${done}`); await loadDocs(id, card); }
  });

  // ── AI chat history: inside a lead card and in the «Диалоги с ИИ» tab ─────
  const roleLabel = (r) => (r === 'user' ? 'Клиент' : 'Lanvek AI');
  function chatLogHtml(messages) {
    if (!messages || !messages.length) return '<p class="muted small">Сообщений нет.</p>';
    return `<div class="chat-log">${messages.map((m) => `
      <div class="bubble ${m.role === 'user' ? 'user' : 'bot'}">
        <div class="bubble-meta"><b>${esc(roleLabel(m.role))}</b><span>${esc(ruDateTime(m.created_at))}</span></div>
        <div class="bubble-text">${esc(m.content)}</div>
        ${(m.hotels || []).length ? `<div class="bubble-hotels">Показаны отели: ${m.hotels.map(esc).join(', ')}</div>` : ''}
      </div>`).join('')}</div>`;
  }
  function chatSectionHtml(l) {
    const n = l.chat_count || 0;
    const open = state.openChat.has(l.id);
    return `
      <section class="agent chat-history${open ? ' open' : ''}" data-chat-section>
        <button class="agent-toggle" type="button" aria-expanded="${open}" data-chat-toggle>
          <span class="agent-title">${icon('i-file')}<b>История чата</b><small>${n ? `сообщений: ${n}` : 'переписка не сохранена'}</small></span>${icon('i-chevron')}
        </button>
        <div class="agent-body" data-chat-body ${open ? '' : 'hidden'}>${open && state.chats[l.id] ? chatLogHtml(state.chats[l.id]) : ''}</div>
      </section>`;
  }

  $('#leads-list').addEventListener('click', async (e) => {
    const toggle = e.target.closest('[data-chat-toggle]'); if (!toggle) return;
    const card = toggle.closest('.lead'); const id = Number(card.dataset.id);
    const open = !state.openChat.has(id);
    open ? state.openChat.add(id) : state.openChat.delete(id);
    const section = $('[data-chat-section]', card); section.classList.toggle('open', open);
    toggle.setAttribute('aria-expanded', String(open));
    const body = $('[data-chat-body]', card); body.hidden = !open;
    if (open) {
      body.innerHTML = '<p class="muted small">Загрузка…</p>';
      try {
        const res = await api(`/api/admin/leads/${id}/chat`);
        state.chats[id] = res.messages; body.innerHTML = chatLogHtml(res.messages);
      } catch (ex) { fail(ex); body.innerHTML = '<p class="muted small">Не удалось загрузить переписку.</p>'; }
    }
  });

  const CHAT_FILTERS = [{ id: 'all', label: 'Все' }, { id: 'with_lead', label: 'С заявкой' }, { id: 'without_lead', label: 'Без заявки' }];
  async function loadSessions() {
    try {
      const params = new URLSearchParams({ filter: state.chatFilter, q: state.chatQ });
      const data = await api(`/api/admin/sessions?${params}`);
      state.sessions = data.sessions; state.loadedChats = true; renderSessions();
    } catch (ex) { fail(ex); }
  }
  function renderSessions() {
    $('#chat-filter').innerHTML = CHAT_FILTERS.map((f) => `<button class="pill${state.chatFilter === f.id ? ' active' : ''}" type="button" data-chat-filter="${f.id}" aria-pressed="${state.chatFilter === f.id}">${f.label}</button>`).join('');
    const items = state.sessions;
    $('#chats-list').innerHTML = items.length ? items.map(sessionHtml).join('')
      : '<div class="card empty">Диалогов по выбранным условиям нет.</div>';
  }
  function sessionHtml(s) {
    const open = state.openSess.has(s.session_id);
    const badge = s.lead_id ? `<span class="chip chip-hot">Заявка № ${esc(s.lead_id)}</span>` : '<span class="chip chip-none">Без заявки</span>';
    return `
      <article class="card lead sess" data-sid="${esc(s.session_id)}">
        <div class="lead-top">
          <div class="lead-who">
            <div class="lead-name">${badge} <small class="muted">${esc(s.session_id.slice(0, 8))}…</small></div>
            <div class="lead-meta">${esc(ruDateTime(s.started_at))} — ${esc(ruDateTime(s.last_at))} · сообщений: ${esc(s.messages)}</div>
            <div class="sess-preview">${esc(s.preview || '—')}</div>
          </div>
        </div>
        <div class="lead-actions">
          <button class="btn btn-ghost grow" type="button" data-sess-open aria-expanded="${open}">${icon('i-chevron')}<span>${open ? 'Скрыть переписку' : 'Показать переписку'}</span></button>
          <button class="btn btn-danger" type="button" data-sess-delete>${icon('i-trash')}<span>Удалить</span></button>
        </div>
        <div class="sess-log" data-sess-log ${open ? '' : 'hidden'}>${open && state.chats[s.session_id] ? chatLogHtml(state.chats[s.session_id]) : ''}</div>
      </article>`;
  }
  $('#chat-filter').addEventListener('click', (e) => { const b = e.target.closest('[data-chat-filter]'); if (b) { state.chatFilter = b.dataset.chatFilter; loadSessions(); } });
  let chatSearchTimer = null;
  $('#chat-search').addEventListener('input', (e) => { state.chatQ = e.target.value.trim(); clearTimeout(chatSearchTimer); chatSearchTimer = setTimeout(loadSessions, 250); });
  $('#chats-list').addEventListener('click', async (e) => {
    const card = e.target.closest('.sess'); if (!card) return;
    const sid = card.dataset.sid;
    const openBtn = e.target.closest('[data-sess-open]');
    if (openBtn) {
      const open = !state.openSess.has(sid);
      open ? state.openSess.add(sid) : state.openSess.delete(sid);
      const log = $('[data-sess-log]', card); log.hidden = !open;
      openBtn.setAttribute('aria-expanded', String(open)); $('span', openBtn).textContent = open ? 'Скрыть переписку' : 'Показать переписку';
      if (open) {
        log.innerHTML = '<p class="muted small">Загрузка…</p>';
        try { const res = await api(`/api/admin/sessions/${encodeURIComponent(sid)}/chat`); state.chats[sid] = res.messages; log.innerHTML = chatLogHtml(res.messages); }
        catch (ex) { fail(ex); log.innerHTML = '<p class="muted small">Не удалось загрузить переписку.</p>'; }
      }
      return;
    }
    const del = e.target.closest('[data-sess-delete]');
    if (del) {
      if (!del.classList.contains('confirm')) {
        del.classList.add('confirm'); del.querySelector('span').textContent = 'Точно удалить?';
        setTimeout(() => { del.classList.remove('confirm'); const sp = del.querySelector('span'); if (sp) sp.textContent = 'Удалить'; }, 4000);
        return;
      }
      try {
        await api(`/api/admin/sessions/${encodeURIComponent(sid)}`, { method: 'DELETE' });
        state.sessions = state.sessions.filter((x) => x.session_id !== sid); state.openSess.delete(sid); delete state.chats[sid];
        renderSessions(); toast('Диалог удалён');
      } catch (ex) { fail(ex); }
    }
  });

  // ── rates & hotels ───────────────────────────────────────────────────────
  async function loadCatalog() {
    try {
      const [rates, hotels] = await Promise.all([api('/api/admin/settings'), api('/api/admin/hotels')]);
      state.rates = rates; state.hotels = hotels.hotels; state.loadedCatalog = true;
      renderRates(); renderHotels();
      await loadDirectories();
    } catch (ex) { fail(ex); }
  }

  const fxNum = (n) => (n == null ? '—' : `${nf.format(Math.round(Number(n) * 100) / 100).replace(/\u00a0|\u202f/g, ' ')} ₸`);
  let fxMode = 'auto';

  function showFxMode(mode) {
    fxMode = mode;
    document.querySelectorAll('[data-fx-mode]').forEach((b) => b.setAttribute('aria-checked', String(b.dataset.fxMode === mode)));
    $('#fx-auto').hidden = mode !== 'auto'; $('#rates-form').hidden = mode !== 'manual';
  }

  function renderRates() {
    const r = state.rates; if (!r) return;
    showFxMode(r.fx_mode === 'manual' ? 'manual' : 'auto');
    $('#rate-usd').value = r.usd_kzt; $('#rate-eur').value = r.eur_kzt;
    $('#nbk-usd').textContent = fxNum(r.nbk_usd_kzt); $('#nbk-eur').textContent = fxNum(r.nbk_eur_kzt);
    $('#eff-usd').textContent = fxNum(r.effective_usd_kzt); $('#eff-eur').textContent = fxNum(r.effective_eur_kzt);
    $('#fx-spread').value = r.fx_spread_kzt;
    const src = r.fx_source === 'er-api' ? 'резервный источник (НБ РК недоступен)' : 'НБ РК';
    let upd = r.fx_updated_at ? `Обновлено: ${ruDateTime(r.fx_updated_at)}, источник: ${src}${r.fx_rate_date && r.fx_source !== 'er-api' ? `, курс на ${r.fx_rate_date}` : ''}.` : 'Курс Нацбанка ещё не загружен — нажмите «Обновить с НБ РК сейчас».';
    if (r.fx_error) upd += ' Последняя попытка обновления не удалась, действует сохранённый курс.';
    $('#fx-updated').textContent = upd;
    $('#rates-hint').textContent = fxMode === 'manual'
      ? `Сейчас на сайте: 1 $ = ${fxNum(r.effective_usd_kzt)}, 1 € = ${fxNum(r.effective_eur_kzt)}. Курс по умолчанию из настроек сервера: 1 $ = ${r.usd_kzt_default} ₸.`
      : `Курс на сайте = курс НБ РК + надбавка ${fxNum(r.fx_spread_kzt)}. Нацбанк опрашивается автоматически раз в 6 часов.`;
  }

  async function refreshHotelsAfterRates() {
    const h = await api('/api/admin/hotels'); state.hotels = h.hotels; renderHotels();   // $/night shown at the new rate
  }

  async function patchSettings(body, okText, btn) {
    if (btn) btn.disabled = true;
    try {
      state.rates = await api('/api/admin/settings', { method: 'PATCH', body });
      renderRates(); toast(okText); await refreshHotelsAfterRates();
    } catch (ex) { fail(ex); } finally { if (btn) btn.disabled = false; }
  }

  document.querySelectorAll('[data-fx-mode]').forEach((b) => b.addEventListener('click', async () => {
    const mode = b.dataset.fxMode; if (mode === fxMode) return;
    showFxMode(mode);
    await patchSettings({ fx_mode: mode }, mode === 'auto' ? 'Включён автоматический курс' : 'Включён ручной курс');
  }));

  $('#spread-form').addEventListener('submit', (e) => {
    e.preventDefault();
    const v = Number($('#fx-spread').value);
    if (!Number.isFinite(v) || v < 0 || v > 20) { toast('Надбавка — число от 0 до 20 ₸', true); return; }
    patchSettings({ fx_spread_kzt: v }, 'Надбавка сохранена и применена', $('#spread-save'));
  });

  $('#fx-sync').addEventListener('click', async () => {
    const btn = $('#fx-sync'); btn.disabled = true; btn.classList.add('busy');
    try {
      state.rates = await api('/api/admin/settings/sync-nbk', { method: 'POST' });
      renderRates(); toast('Курсы обновлены с НБ РК'); await refreshHotelsAfterRates();
    } catch (ex) {
      fail(ex);
      try { state.rates = await api('/api/admin/settings'); renderRates(); } catch (_) { /* keep the old view */ }
    } finally { btn.disabled = false; btn.classList.remove('busy'); }
  });

  $('#rates-form').addEventListener('submit', (e) => {
    e.preventDefault();
    const usdV = Number($('#rate-usd').value); const eurV = Number($('#rate-eur').value);
    if (!Number.isInteger(usdV) || !Number.isInteger(eurV) || usdV < 50 || eurV < 50 || usdV > 5000 || eurV > 5000) { toast('Введите курсы целыми числами от 50 до 5000', true); return; }
    patchSettings({ usd_kzt: usdV, eur_kzt: eurV }, 'Курсы сохранены и применены', $('#rates-save'));
  });


  // ── agency requisites and the operator directory (settings tab) ─────────
  const operatorRow = (o = {}) => `
    <div class="operator-row" data-operator>
      <label class="field"><span class="field-label">Название</span><input data-o="name" maxlength="80" value="${esc(o.name || '')}" autocomplete="off"></label>
      <label class="field"><span class="field-label">Юридическое наименование</span><input data-o="legal_name" maxlength="200" value="${esc(o.legal_name || '')}" autocomplete="off" placeholder="ТОО «…»"></label>
      <label class="field"><span class="field-label">№ лицензии</span><input data-o="license_number" maxlength="80" value="${esc(o.license_number || '')}" autocomplete="off"></label>
      <label class="field"><span class="field-label">Дата лицензии</span><input data-o="license_date" inputmode="numeric" maxlength="10" value="${esc(isoToRu(o.license_date))}" autocomplete="off" placeholder="ДД.ММ.ГГГГ" data-date></label>
      <button class="btn btn-ghost btn-sm" type="button" data-o-remove aria-label="Удалить туроператора">${icon('i-trash')}</button>
    </div>`;

  function renderOperators() { $('#operators-list').innerHTML = state.operators.map(operatorRow).join(''); }
  function renderAgency() {
    const a = state.agency; if (!a) return;
    Object.entries(a).forEach(([k, v]) => { const el = $(`#agency-form [name="${k}"]`); if (el) el.value = v ?? ''; });
  }
  async function loadDirectories() {
    const [ops, agency] = await Promise.all([api('/api/admin/operators'), api('/api/admin/agency')]);
    state.operators = ops.operators; state.agency = agency.agency; renderOperators(); renderAgency();
  }

  $('#operator-add').addEventListener('click', () => { $('#operators-list').insertAdjacentHTML('beforeend', operatorRow({})); const last = $('#operators-list').lastElementChild; $('input', last).focus({ preventScroll: false }); });
  $('#operators-list').addEventListener('click', (e) => { const b = e.target.closest('[data-o-remove]'); if (b) b.closest('[data-operator]').remove(); });
  $('#operators-list').addEventListener('input', (e) => { if (e.target.matches('[data-date]')) e.target.value = maskDate(e.target.value); });
  $('#operators-save').addEventListener('click', async () => {
    const operators = [...document.querySelectorAll('#operators-list [data-operator]')].map((row) => Object.fromEntries(['name', 'legal_name', 'license_number', 'license_date'].map((f) => [f, $(`[data-o="${f}"]`, row).value.trim()])));
    const btn = $('#operators-save'); btn.disabled = true;
    try {
      const res = await api('/api/admin/operators', { method: 'PUT', body: { operators } });
      state.operators = res.operators; renderOperators(); toast('Справочник туроператоров сохранён');
      loadLeads();
    } catch (ex) { fail(ex); } finally { btn.disabled = false; }
  });
  $('#agency-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const body = Object.fromEntries([...new FormData(e.target).entries()].map(([k, v]) => [k, String(v).trim()]));
    const btn = $('#agency-save'); btn.disabled = true;
    try { const res = await api('/api/admin/agency', { method: 'PUT', body }); state.agency = res.agency; toast('Реквизиты агентства сохранены'); } catch (ex) { fail(ex); } finally { btn.disabled = false; }
  });

  const stars = (n) => `${esc(n)}${icon('i-star')}`;
  function hotelRow(h) {
    return `
      <div class="hotel-row" data-id="${esc(h.id)}">
        <div class="hotel-name"><b>${esc(h.name)}</b><span>${esc(h.country)} · ${esc(h.resort)} · ${stars(h.stars)}</span></div>
        <label class="field"><span class="field-label">Цена за ночь, $</span><input type="number" inputmode="decimal" min="1" step="1" data-price value="${esc(Math.round(h.price_night_usd))}"></label>
        <label class="field"><span class="field-label">Рейтинг</span><input type="number" inputmode="decimal" min="0" max="5" step="0.1" data-rating value="${esc(h.rating)}"></label>
        <label class="switch"><input type="checkbox" data-firstline ${h.first_line ? 'checked' : ''}><span class="track"></span><span>Первая линия</span></label>
        <button class="btn btn-primary" type="button" data-save-hotel>Сохранить</button>
      </div>`;
  }

  function renderHotels() {
    const q = state.hotelQ;
    const items = state.hotels.filter((h) => !q || `${h.name} ${h.country} ${h.resort}`.toLowerCase().includes(q));
    $('#hotels-list').innerHTML = items.length ? items.map(hotelRow).join('') : '<div class="empty">Отели не найдены.</div>';
  }
  $('#hotel-search').addEventListener('input', (e) => { state.hotelQ = e.target.value.trim().toLowerCase(); renderHotels(); });

  $('#hotels-list').addEventListener('click', async (e) => {
    const btn = e.target.closest('[data-save-hotel]'); if (!btn) return;
    const row = btn.closest('.hotel-row'); const id = row.dataset.id;
    const price = Number($('[data-price]', row).value); const rating = Number($('[data-rating]', row).value);
    if (!(price > 0) || !(rating >= 0 && rating <= 5)) { toast('Проверьте цену (> 0) и рейтинг (0–5)', true); return; }
    btn.disabled = true;
    try {
      const res = await api(`/api/admin/hotels/${encodeURIComponent(id)}`, { method: 'PATCH', body: { price_night_usd: price, rating, first_line: $('[data-firstline]', row).checked } });
      const i = state.hotels.findIndex((h) => h.id === id); if (i >= 0) state.hotels[i] = res.hotel;
      toast(`Сохранено: ${res.hotel.name}`);
      row.outerHTML = hotelRow(res.hotel);
    } catch (ex) { fail(ex); } finally { btn.disabled = false; }
  });

  // ── boot ─────────────────────────────────────────────────────────────────
  (async () => {
    try { await api('/api/admin/me'); showApp(); await loadLeads(); }
    catch (ex) { if (ex.status !== 401) { showLogin(); } }
  })();
})();
