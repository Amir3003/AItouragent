/* Altolite AI — manager CRM. All text from the API is escaped; no inline handlers (strict CSP). */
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

  const state = { leads: [], stats: null, status: 'all', grade: 'all', q: '', hotels: [], hotelQ: '', rates: null, loadedCatalog: false };

  // ── API ──────────────────────────────────────────────────────────────────
  class ApiError extends Error { constructor(status, message) { super(message); this.status = status; } }
  async function api(path, { method = 'GET', body } = {}) {
    const res = await fetch(path, {
      method, credentials: 'same-origin',
      headers: body !== undefined ? { 'Content-Type': 'application/json' } : undefined,
      body: body !== undefined ? JSON.stringify(body) : undefined,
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
    if (name === 'catalog' && !state.loadedCatalog) loadCatalog();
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
      state.leads = data.leads; state.stats = data.stats;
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
              <a href="tel:+${esc(l.phone_digits)}">${icon('i-phone')}${esc(l.phone)}</a>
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
        <div class="note-block">
          <label class="field"><span class="field-label">Заметка менеджера</span>
            <textarea maxlength="2000" data-note placeholder="Например: созвонились, ждём ответ по датам">${esc(l.manager_note || '')}</textarea></label>
        </div>
        <div class="lead-actions">
          <a class="btn btn-wa grow" href="${esc(l.whatsapp_url)}" target="_blank" rel="noopener noreferrer">${icon('i-wa')}<span>Открыть в WhatsApp</span></a>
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

  // ── rates & hotels ───────────────────────────────────────────────────────
  async function loadCatalog() {
    try {
      const [rates, hotels] = await Promise.all([api('/api/admin/settings'), api('/api/admin/hotels')]);
      state.rates = rates; state.hotels = hotels.hotels; state.loadedCatalog = true;
      renderRates(); renderHotels();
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
