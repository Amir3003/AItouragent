/**
 * Lanvek AI — frontend client.
 * No inline handlers, no innerHTML with untrusted data (all server text goes through esc()).
 */
'use strict';

// ── helpers ──────────────────────────────────────────────────────────────────
const $ = (id) => document.getElementById(id);
const LANGS = ['en', 'ru', 'kk'];
const LANG_KEY = 'altolite_ai_lang';
const SESSION_HINT_KEY = 'altolite_ai_session'; // "a conversation exists" hint only; the real session is an HttpOnly cookie

const store = {
  get(key) { try { return window.localStorage.getItem(key); } catch (_) { return null; } },
  set(key, value) { try { window.localStorage.setItem(key, value); } catch (_) { /* private mode */ } },
  remove(key) { try { window.localStorage.removeItem(key); } catch (_) { /* private mode */ } },
};

// Per-tab storage (survives F5, not a new tab): the last submitted request, so the passport form stays reachable.
const tabStore = {
  get(key) { try { return window.sessionStorage.getItem(key); } catch (_) { return null; } },
  set(key, value) { try { window.sessionStorage.setItem(key, value); } catch (_) { /* storage unavailable */ } },
  remove(key) { try { window.sessionStorage.removeItem(key); } catch (_) { /* storage unavailable */ } },
};
const LAST_LEAD_ID = 'last_lead_id';
const LAST_LEAD_TOKEN = 'last_upload_token';
const LAST_LEAD_GUESTS = 'last_lead_guests';

// Strict vector icons: no system emoji or pictographic glyphs anywhere in the web UI.
const ICON_CHECK = '<svg class="icon" viewBox="0 0 16 16" width="1em" height="1em" aria-hidden="true" focusable="false"><path d="M3.2 8.4l3 3 6.6-6.8" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>';
const ICON_STAR = '<svg class="icon" viewBox="0 0 16 16" width="1em" height="1em" aria-hidden="true" focusable="false"><path d="M8 1.4l1.9 4.1 4.5.5-3.3 3 .9 4.4L8 11.3l-4 2.1.9-4.4-3.3-3 4.5-.5z" fill="currentColor"/></svg>';

const state = {
  lang: 'en',
  busy: false,
  results: [],
  slots: null,
  prompts: { en: [], ru: [], kk: [] },
  lastStatus: 'awaiting',
  activeHotelId: null,
  leadComment: null,   // the guest's clarifications from the chat, offered in the booking form
};

function t(key, ...args) {
  const chain = state.lang === 'kk' ? ['kk', 'ru', 'en'] : [state.lang, 'en'];
  for (const lang of chain) {
    const value = TRANSLATIONS[lang] && TRANSLATIONS[lang][key];
    if (value !== undefined) return typeof value === 'function' ? value(...args) : value;
  }
  return key;
}

function esc(val) {
  return String(val ?? '')
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;').replace(/'/g, '&#039;');
}

function safeUrl(url) {
  // https images, or our own static files (never protocol-relative "//host" or other schemes)
  return typeof url === 'string' && (/^https:\/\//i.test(url) || (/^\/static\/[\w./-]+$/.test(url) && !url.includes('..'))) ? url : '';
}

const fmtNum = new Intl.NumberFormat('en-US');
const kzt = (n) => `${fmtNum.format(Math.round(n)).replace(/,/g, ' ')} ₸`;
const usd = (n) => `$${fmtNum.format(Math.round(n))}`;
const shortDate = (iso) => { const p = String(iso || '').split('-'); return p.length === 3 ? `${p[2]}.${p[1]}` : String(iso || ''); };
const WEEKDAY_SHORT = {
  ru: ['Вс', 'Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб'], en: ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'],
  kk: ['Жс', 'Дс', 'Сс', 'Ср', 'Бс', 'Жм', 'Сн'],
};
const weekdayShort = (iso) => {
  const p = String(iso || '').split('-').map(Number);
  if (p.length !== 3 || p.some(Number.isNaN)) return '';
  return (WEEKDAY_SHORT[state.lang] || WEEKDAY_SHORT.ru)[new Date(Date.UTC(p[0], p[1] - 1, p[2])).getUTCDay()];
};
const fmtDuration = (d) => {
  const m = /^(\d+)h (\d+)m$/.exec(d || '');
  if (!m || state.lang === 'en') return d || '';
  return state.lang === 'kk' ? `${m[1]} сағ ${m[2]} мин` : `${m[1]} ч ${m[2]} мин`;
};
const BAGGAGE_STD = /^23 kg check-in \+ 8 kg cabin baggage/;
const fmtBaggage = (b) => {
  if (!BAGGAGE_STD.test(b || '')) return b || '';
  if (state.lang === 'kk') return 'Жүк: 23 кг + қол жүгі 8 кг, әр жолаушыға';
  return state.lang === 'ru' ? 'Багаж 23 кг + ручная кладь 8 кг на человека' : (b || '');
};
const isLiveHotel = (h) => !!h && (h.hotel_price_source === 'live' || h.hotel_price_source === 'cached_live') && !!safeUrl(h.booking_url);
const hotelAgeMin = (h) => {
  const ts = h && h.hotel_fetched_at ? Date.parse(h.hotel_fetched_at) : NaN;
  return Number.isFinite(ts) ? Math.max(0, Math.round((Date.now() - ts) / 60000)) : null;
};
const hotelBadge = (h) => { const age = hotelAgeMin(h); return age === null ? t('hotel_live_badge') : `${t('hotel_live_badge')} · ${t('flight_fresh', age)}`; };
const ICON_ARROW_DOWN = '<svg class="icon" viewBox="0 0 16 16" width="1em" height="1em" aria-hidden="true" focusable="false"><path d="M8 3v9.2M4 8.4l4 4 4-4" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>';
const ICON_EXTERNAL = '<svg class="icon" viewBox="0 0 16 16" width="1em" height="1em" aria-hidden="true" focusable="false"><path d="M6.5 3.5H4a1.5 1.5 0 0 0-1.5 1.5v7A1.5 1.5 0 0 0 4 13.5h7a1.5 1.5 0 0 0 1.5-1.5V9.5M9 2.5h4.5V7M13.2 2.8 7.5 8.5" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>';
// Secondary, opens in a new tab with our partner marker; the primary CTA stays "leave a request".
const hotellookLink = (h) => (isLiveHotel(h)
  ? `<a class="hotellook-link" href="${esc(safeUrl(h.booking_url))}" target="_blank" rel="noopener noreferrer sponsored">${ICON_EXTERNAL}<span>${esc(t('hotel_check_hotellook'))}</span></a>` : '');
const isLiveFlight = (f) => !!f && (f.price_source === 'live' || f.price_source === 'cached_live');
const flightStops = (f) => ((f.stops || 0) > 0 ? t('flight_transfers', f.stops) : t('flight_nonstop'));
const flightAgeMin = (f) => {
  const ts = f && f.fetched_at ? Date.parse(f.fetched_at) : NaN;
  return Number.isFinite(ts) ? Math.max(0, Math.round((Date.now() - ts) / 60000)) : null;
};
// Live fares are cached search results, so the badge says "fare guide" (and how fresh it is); local fallback stays "indicative".
const flightBadge = (f) => {
  if (!isLiveFlight(f)) return t('flight_indicative');
  const age = flightAgeMin(f);
  return age === null ? t('flight_live_badge') : `${t('flight_live_badge')} · ${t('flight_fresh', age)}`;
};
// The catalogue copy comes from the server in three languages; a missing Kazakh field falls back to English, never to Russian.
const pickLang = (hotel, base) => {
  if (state.lang === 'kk') { const v = hotel[`${base}_kk`]; return (Array.isArray(v) ? v.length : v) ? v : hotel[`${base}_en`]; }
  return state.lang === 'en' ? hotel[`${base}_en`] : hotel[`${base}_ru`];
};

// ── API ──────────────────────────────────────────────────────────────────────
class ApiError extends Error {
  constructor(message, { status = 0, code = '', errors = [], retryAfter = null } = {}) {
    super(message);
    this.status = status;
    this.code = code;
    this.errors = errors;
    this.retryAfter = retryAfter;
  }
}

async function apiFetch(path, { method = 'GET', body, timeoutMs = 15000, headers = {} } = {}) {
  const controller = new AbortController();
  let timedOut = false;
  const timer = setTimeout(() => { timedOut = true; controller.abort(); }, timeoutMs);
  try {
    const res = await fetch(path, {
      method,
      credentials: 'same-origin',
      headers: { Accept: 'application/json', ...(body === undefined ? {} : { 'Content-Type': body instanceof Blob ? 'application/octet-stream' : 'application/json' }), ...headers },
      body: body === undefined ? undefined : (body instanceof Blob ? body : JSON.stringify(body)),
      signal: controller.signal,
    });
    let data = null;
    try { data = await res.json(); } catch (_) { /* non-JSON error page */ }
    if (!res.ok) {
      const errors = (data && Array.isArray(data.errors)) ? data.errors : [];
      const message = errors.length ? errors[0].message
        : (data && (data.message || (typeof data.detail === 'string' && data.detail))) || res.statusText;
      throw new ApiError(message, { status: res.status, errors, retryAfter: res.headers.get('Retry-After') });
    }
    return data;
  } catch (err) {
    if (err instanceof ApiError) throw err;
    if (timedOut) throw new ApiError('timeout', { code: 'timeout' });
    if (err && err.name === 'AbortError') throw new ApiError('aborted', { code: 'aborted' });
    throw new ApiError('network', { code: 'network' });
  } finally {
    clearTimeout(timer);
  }
}

function errorMessage(err) {
  if (err.code === 'timeout') return t('err_timeout');
  if (err.code === 'network') return t('err_network');
  if (err.status === 429) return t('err_rate');
  if (err.status >= 500) return t('err_server');
  return err.message && err.status ? err.message : t('err_generic');
}

function toast(text) {
  const el = document.createElement('div');
  el.className = 'toast';
  el.setAttribute('role', 'alert');
  el.textContent = text;
  document.body.appendChild(el);
  setTimeout(() => el.remove(), 5000);
}

// ── modal manager (single source of truth for open/close) ────────────────────
const Modals = {
  stack: [],
  openers: new Map(),
  open(el) {
    if (!el || this.stack.includes(el)) return;
    this.openers.set(el, document.activeElement);
    el.classList.remove('hidden');
    el.classList.add('is-open');
    this.stack.push(el);
    document.body.classList.add('modal-open');
    const focusable = el.querySelector('input, button, [href], [tabindex]:not([tabindex="-1"])');
    if (focusable) focusable.focus({ preventScroll: true });
  },
  close(el) {
    if (!el || !this.stack.includes(el)) return;
    el.classList.remove('is-open');
    el.classList.add('hidden');
    this.stack = this.stack.filter((m) => m !== el);
    if (!this.stack.length) document.body.classList.remove('modal-open');
    const opener = this.openers.get(el);
    this.openers.delete(el);
    if (opener && typeof opener.focus === 'function' && document.contains(opener)) opener.focus({ preventScroll: true });
    if (el.id === 'hotel-modal') state.activeHotelId = null;
  },
  closeTop() { this.close(this.stack[this.stack.length - 1]); },
  isOpen(el) { return this.stack.includes(el); },
};

document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape') {
    const top = Modals.stack[Modals.stack.length - 1];
    if (top && top.id === 'passport-modal') { passportEscape(); return; }   // never drops half-typed passport data
    Modals.closeTop(); return;
  }
  if (e.key === 'Tab' && Modals.stack.length) {
    const top = Modals.stack[Modals.stack.length - 1];
    const items = [...top.querySelectorAll('button, input, [href], select, textarea, [tabindex]:not([tabindex="-1"])')]
      .filter((n) => !n.disabled && n.offsetParent !== null);
    if (!items.length) return;
    const first = items[0];
    const last = items[items.length - 1];
    if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
    else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
  }
});

// A backdrop click closes a modal only when the press AND the release both happened on the backdrop:
// selecting text inside a field and letting go outside the card yields a click whose target is the overlay.
let pressedOn = null;
document.addEventListener('pointerdown', (e) => { pressedOn = e.target; }, true);
document.addEventListener('click', (e) => {
  const overlay = e.target.classList && e.target.classList.contains('overlay') ? e.target : null;
  if (overlay) {
    if (overlay.id === 'passport-modal') return;                      // passport form: only its own buttons close it
    if (pressedOn === overlay) Modals.close(overlay);
    return;
  }
  const closer = e.target.closest('[data-close-modal]');
  if (!closer) return;
  if (closer.dataset.closeModal === 'passport-modal') { requestClosePassport(); return; }
  Modals.close($(closer.dataset.closeModal));
});

// Broken hotel photos must not leave empty boxes (error events do not bubble -> capture).
const PHOTO_FALLBACK = '/static/photo-fallback.svg';
const ZOOM_ICON = '<span class="zoom-icon" aria-hidden="true"><svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><circle cx="11" cy="11" r="6.5"/><path d="M16 16l4.5 4.5M11 8.5v5M8.5 11h5"/></svg></span>';
document.addEventListener('error', (e) => {
  const el = e.target;
  if (!el || el.tagName !== 'IMG') return;
  if (el.dataset.fallback && !el.dataset.fellBack) { el.dataset.fellBack = '1'; el.src = el.dataset.fallback; return; }
  el.classList.add('img-broken');
}, true);

// ── i18n / language ──────────────────────────────────────────────────────────
function initialLang() {
  const saved = store.get(LANG_KEY);
  if (saved && LANGS.includes(saved)) return saved;
  const nav = (navigator.language || 'en').slice(0, 2).toLowerCase();
  return LANGS.includes(nav) ? nav : 'en';
}

function applyStaticI18n() {
  document.documentElement.lang = state.lang;
  document.querySelectorAll('[data-i18n]').forEach((el) => { el.textContent = t(el.dataset.i18n); });
  document.querySelectorAll('[data-i18n-html]').forEach((el) => { el.innerHTML = t(el.dataset.i18nHtml); }); // trusted dictionary only
  document.querySelectorAll('[data-i18n-placeholder]').forEach((el) => { el.placeholder = t(el.dataset.i18nPlaceholder); });
  document.querySelectorAll('[data-i18n-aria]').forEach((el) => { el.setAttribute('aria-label', t(el.dataset.i18nAria)); });
  document.querySelectorAll('[data-legal]').forEach((a) => { a.href = `/${a.dataset.legal}?lang=${state.lang}`; });   // the legal pages open in the chosen language
  document.querySelectorAll('.lang-btn').forEach((btn) => {
    const active = btn.dataset.lang.toLowerCase() === state.lang;
    btn.classList.toggle('active', active);
    btn.setAttribute('aria-pressed', String(active));
  });
}

// The greeting bubble is the only chat text the client owns (replies come from the server), so it follows the language switch.
let welcomeEl = null;
function renderWelcome() {
  if (!welcomeEl || !welcomeEl.isConnected) return;
  const bubble = welcomeEl.querySelector('.bubble');
  bubble.textContent = '';
  renderReply(bubble, t('welcome_msg'));
}

function setLanguage(lang) {
  state.lang = LANGS.includes(lang) ? lang : 'en';
  store.set(LANG_KEY, state.lang);
  applyStaticI18n();
  renderWelcome();
  renderPassportResume();
  renderPrompts();
  renderStatus();
  if (state.results.length) renderResults(state.results);
  else renderEmpty(state.lastStatus);
  if (Modals.isOpen($('hotel-modal'))) renderHotelModal();
  if (Modals.isOpen($('booking-modal'))) renderBookingSummary();
}

// ── chat ─────────────────────────────────────────────────────────────────────
const messagesEl = $('agent-messages');
const inputEl = $('user-input');
const sendBtn = $('send-button');

// Structured assistant text: "• Label: value" lines become a labelled list, blank lines separate paragraphs.
// Built with createElement/textContent only, so server text can never inject markup.
const BULLET_RE = /^[•·]\s+([^:]{1,60}):\s*(.*)$/;
// The key facts of a selection (destination, dates, party, meals, price, top pick, passports) are shown as a small card with a vector icon per
// row. The row is recognised by its label in any of the three languages; a list with fewer than two recognised rows keeps the plain dotted look.
const FACT_ICONS = [
  ['rs-route', /^(направлен|destination|бағыт)/i],
  ['rs-calendar', /^(даты|dates|күндер)/i],
  ['rs-users', /^(состав|party|құрам)/i],
  ['rs-meal', /^(питани|meals?\b|тамақ)/i],
  ['rs-price', /^(стоимост|full package|package price|толық пакет|құны)/i],
  ['rs-star', /^(главная|top pick|басты)/i],
  ['rs-shield', /^(проверка паспорт|passport|төлқұжат)/i],
];
const factIcon = (label) => { const hit = FACT_ICONS.find(([, rx]) => rx.test(label.trim())); return hit ? hit[0] : null; };

function svgIcon(id) {
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  svg.setAttribute('class', 'fact-icon');
  svg.setAttribute('width', '15');
  svg.setAttribute('height', '15');
  svg.setAttribute('aria-hidden', 'true');
  svg.setAttribute('focusable', 'false');
  const use = document.createElementNS('http://www.w3.org/2000/svg', 'use');
  use.setAttribute('href', `#${id}`);
  svg.appendChild(use);
  return svg;
}

function renderReply(bubble, text) {
  bubble.classList.add('reply');
  let list = null;
  let gap = false;
  let first = true;
  const place = (el) => {
    if (gap && !first) el.classList.add('reply-gap');
    bubble.appendChild(el);
    gap = false;
    first = false;
  };
  String(text).split('\n').forEach((raw) => {
    const line = raw.trim();
    if (!line) { list = null; gap = true; return; }
    const bullet = BULLET_RE.exec(line);
    if (bullet) {
      if (!list) { list = document.createElement('ul'); list.className = 'reply-list'; place(list); }
      const li = document.createElement('li');
      const label = document.createElement('strong');
      label.textContent = `${bullet[1]}:`;
      const value = document.createElement('span');
      value.className = 'fact-value';
      value.textContent = bullet[2];
      const icon = factIcon(bullet[1]);
      if (icon) li.dataset.icon = icon;
      li.append(label, document.createTextNode(' '), value);
      list.appendChild(li);
      return;
    }
    list = null;
    const p = document.createElement('p');
    p.textContent = line;
    if (first) p.classList.add('reply-lead-candidate');
    place(p);
  });
  // A list with two or more recognised key facts becomes the card: an icon in front of every row.
  bubble.querySelectorAll('ul.reply-list').forEach((ul) => {
    const rows = [...ul.children];
    if (rows.filter((li) => li.dataset.icon).length < 2) return;
    ul.classList.add('reply-facts');
    rows.forEach((li) => {
      const wrap = document.createElement('span');
      wrap.className = 'fact-label';
      wrap.append(svgIcon(li.dataset.icon || 'rs-star'), li.querySelector('strong'));
      li.prepend(wrap);
    });
  });
  // The sentence that introduces the bullet list is the lead: set it in bold.
  const lead = bubble.querySelector('p.reply-lead-candidate');
  if (lead && lead.nextElementSibling && lead.nextElementSibling.classList.contains('reply-list')) lead.classList.add('reply-lead');
  bubble.querySelectorAll('.reply-lead-candidate').forEach((el) => el.classList.remove('reply-lead-candidate'));
}

function addMessage(role, text, extraClass = '') {
  const item = document.createElement('div');
  item.className = `agent-message ${role} ${extraClass}`.trim();
  const bubble = document.createElement('div');
  if (role === 'assistant' && !extraClass) {
    bubble.className = 'bubble';
    renderReply(bubble, text);
  } else {
    bubble.className = 'bubble pre-line';
    bubble.textContent = text;
  }
  item.appendChild(bubble);
  messagesEl.appendChild(item);
  scrollChatToEnd(role === 'user');
  return item;
}

// ── scrolling rules (iOS Safari) ─────────────────────────────────────────────
// Nothing here reacts to typing, focus or viewport changes and the page itself is never scrolled from code except
// by the user's own tap, so opening or closing the on-screen keyboard never moves the page. The chat list follows new messages only when the reader is
// already at its end (or has just sent a message); scrolling up to re-read is left alone.
const BOTTOM_SLACK_PX = 80;
const chatScroll = { stickToBottom: true };
const touch = { active: false };
const canHover = window.matchMedia('(hover: hover) and (pointer: fine)').matches;
const narrowScreen = window.matchMedia('(max-width: 900px)');
const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
let revealedOnce = false;

messagesEl.addEventListener('scroll', () => {
  chatScroll.stickToBottom = messagesEl.scrollHeight - messagesEl.scrollTop - messagesEl.clientHeight <= BOTTOM_SLACK_PX;
}, { passive: true });
['touchstart'].forEach((name) => window.addEventListener(name, () => { touch.active = true; }, { passive: true }));
['touchend', 'touchcancel'].forEach((name) => window.addEventListener(name, () => { touch.active = false; }, { passive: true }));

function scrollChatToEnd(force) {
  if (!force && !chatScroll.stickToBottom) return;
  messagesEl.scrollTop = messagesEl.scrollHeight;
  chatScroll.stickToBottom = true;
}

function revealResults() {
  $('results-section').scrollIntoView({ behavior: reducedMotion.matches ? 'auto' : 'smooth', block: 'start' });
}

// The tour cards sit below the chat, which on a phone looks like "the site is only a chat": say so in the last
// message and offer a pill that jumps to the cards.
function addResultsHint() {
  messagesEl.querySelectorAll('.results-hint').forEach((el) => el.remove());
  const item = document.createElement('div');
  item.className = 'agent-message assistant results-hint';
  const bubble = document.createElement('div');
  bubble.className = 'bubble';
  const text = document.createElement('p');
  text.dataset.i18n = 'results_hint';
  text.textContent = t('results_hint');
  const button = document.createElement('button');
  button.type = 'button';
  button.className = 'jump-results';
  button.dataset.action = 'view-results';
  const label = document.createElement('span');
  label.dataset.i18n = 'view_results';
  label.textContent = t('view_results');
  button.appendChild(label);
  button.insertAdjacentHTML('beforeend', ICON_ARROW_DOWN);
  bubble.append(text, button);
  item.appendChild(bubble);
  messagesEl.appendChild(item);
  scrollChatToEnd(false);
}

// First finished search on a narrow screen: bring the cards into view once - but never against the reader:
// not while a finger is on the screen, not after the page was scrolled by hand while waiting, not while typing.
function maybeRevealResultsOnce(pageYAtSend) {
  if (revealedOnce || !narrowScreen.matches || touch.active || inputEl.value) return;
  if (Math.abs(window.scrollY - pageYAtSend) > 48) return;
  if ($('results-section').getBoundingClientRect().top < window.innerHeight * 0.5) return;   // already on screen
  revealedOnce = true;
  if (document.activeElement === inputEl) inputEl.blur();                                    // close the keyboard first
  setTimeout(() => { if (!touch.active && !inputEl.value) revealResults(); }, 350);
}

function renderPrompts() {
  const prompts = state.prompts[state.lang] || [];
  const quick = $('quick-prompts');
  quick.replaceChildren(...prompts.slice(0, 5).map((text) => {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'prompt-chip';
    b.textContent = text;
    b.dataset.prompt = text;
    b.tabIndex = $('quick-prompts-wrap').classList.contains('open') ? 0 : -1;
    return b;
  }));
}

// Example requests live behind one compact toggle; sending a message folds them away again.
function setExamples(open) {
  const wrap = $('quick-prompts-wrap');
  const toggle = $('examples-toggle');
  if (!wrap || !toggle) return;
  wrap.classList.toggle('open', open);
  toggle.setAttribute('aria-expanded', String(open));
  wrap.querySelectorAll('button').forEach((b) => { b.tabIndex = open ? 0 : -1; });
}

$('examples-toggle').addEventListener('click', () => setExamples($('examples-toggle').getAttribute('aria-expanded') !== 'true'));

function setBusy(busy) {
  state.busy = busy;
  sendBtn.disabled = busy;
  sendBtn.setAttribute('aria-busy', String(busy));
  inputEl.setAttribute('aria-busy', String(busy));
}

function renderStatus() {
  const el = $('results-count');
  if (state.lastStatus === 'busy') el.textContent = t('analyzing');
  else if (state.results.length) el.textContent = t('results_found', state.results.length);
  else el.textContent = t('awaiting');
}

async function sendMessage(raw) {
  const text = String(raw || '').trim();
  if (!text || state.busy) return;
  setExamples(false);
  setBusy(true);
  const pageYAtSend = window.scrollY;
  addMessage('user', text);
  inputEl.value = '';
  const typing = addMessage('assistant', t('typing'), 'typing');
  state.lastStatus = 'busy';
  renderStatus();
  let status = 'awaiting';
  try {
    const data = await apiFetch('/api/agent/chat', {
      method: 'POST',
      body: { message: text.slice(0, 1000), lang: state.lang, had_session: Boolean(store.get(SESSION_HINT_KEY)) },
    });
    typing.remove();
    if (data.meta && data.meta.session_expired) {
      // The server dropped the old session (TTL): wipe our copy of it as well, then show the new question and answer.
      clearConversationView();
      addMessage('assistant', t('session_expired'));
      addMessage('user', text);
    }
    addMessage('assistant', data.reply || '');
    store.set(SESSION_HINT_KEY, '1');
    state.slots = data.slots;
    state.leadComment = (data.meta && data.meta.lead_comment) || null;
    if (Array.isArray(data.prompts) && data.prompts.length) state.prompts[state.lang] = data.prompts;
    renderPrompts();
    if (data.state === 'COMPLETE' && data.results && data.results.length) {
      status = 'complete';
      state.results = data.results;
      renderResults(state.results);
      addResultsHint();
      maybeRevealResultsOnce(pageYAtSend);
    } else {
      status = data.state === 'BUDGET_MISMATCH' ? 'budget' : 'incomplete';
      state.results = [];
      renderEmpty(status);
    }
  } catch (err) {
    typing.remove();
    addMessage('assistant', errorMessage(err), 'error');
  } finally {
    state.lastStatus = status;
    renderStatus();
    setBusy(false);
    // Focus is never pulled back on touch screens: an async focus() makes iOS Safari scroll to the input and drops
    // the reader's own scroll position. The keyboard stays open if the user left it open.
    if (canHover && document.activeElement === document.body) inputEl.focus({ preventScroll: true });
  }
}

$('search-form').addEventListener('submit', (e) => { e.preventDefault(); sendMessage(inputEl.value); });
document.addEventListener('click', (e) => {
  if (e.target.closest('[data-action="view-results"]')) { revealResults(); return; }
  const chip = e.target.closest('[data-prompt]');
  if (!chip) return;
  $('ai-chat-section').scrollIntoView({ behavior: 'smooth', block: 'center' });
  sendMessage(chip.dataset.prompt);
});

// Forget everything the page knows about the conversation: messages, cards, slots, country backdrop, session hint, last request (id + upload token).
function clearConversationView() {
  store.remove(SESSION_HINT_KEY);
  state.passportLead = null;
  clearLastLead();                                    // the strip "fill in contract details" belongs to the conversation that is gone
  messagesEl.replaceChildren();
  state.results = [];
  state.slots = null;
  state.leadComment = null;
  revealedOnce = false;
  state.lastStatus = 'awaiting';
  renderEmpty('awaiting');
  renderStatus();
}

$('reset-session-button').addEventListener('click', async () => {
  if (state.busy) return;
  try { await apiFetch('/api/agent/reset', { method: 'POST', body: {} }); } catch (err) { toast(errorMessage(err)); return; }
  clearConversationView();
  addMessage('assistant', t('session_reset_msg'));
});

document.querySelectorAll('.lang-btn').forEach((btn) => {
  btn.addEventListener('click', () => setLanguage(btn.dataset.lang.toLowerCase()));
});

const heroCta = document.querySelector('.hero-section .primary-cta');
if (heroCta) {
  heroCta.addEventListener('click', (e) => {
    e.preventDefault();
    $('ai-chat-section').scrollIntoView({ behavior: 'smooth', block: 'start' });
    if (canHover) setTimeout(() => inputEl.focus({ preventScroll: true }), 400);   // no keyboard pop-up while scrolling on phones
  });
}

// ── results ──────────────────────────────────────────────────────────────────
const resultsEl = $('results');

// ── country backdrop of the results: one full-width FIXED canvas behind the cards (never in the hero) ──────
// Real landscape photos are served locally (static/countries/<slug>.jpg); the vector landscape (.svg) is the offline fallback.
// An image is applied only after it loaded, so a failure never shows a broken box. Two stacked layers cross-fade (0.45s) when the country changes;
// "New itinerary" (no country) fades the canvas out. It stays fixed while the cards scroll over it; an IntersectionObserver on #results-section
// fades the whole canvas in only once the results are on screen (and out again at the hero / the chat).
const COUNTRY_SLUGS = {
  Turkey: 'turkey', Egypt: 'egypt', UAE: 'uae', Thailand: 'thailand', Maldives: 'maldives', Vietnam: 'vietnam',
  Georgia: 'georgia', 'Sri Lanka': 'sri-lanka', Indonesia: 'indonesia', Spain: 'spain',
  Argentina: 'argentina', Italy: 'italy', France: 'france', Greece: 'greece', Czechia: 'czechia', Hungary: 'hungary',
  Cyprus: 'cyprus', Germany: 'germany', Austria: 'austria', Montenegro: 'montenegro', Europe: 'europe',
};
let backdropCountry = null;
let backdropShown = null;

function loadBackdrop(slug, exts, onLoad, onFail) {
  const [ext, ...rest] = exts;
  if (!ext) { onFail(); return; }
  const url = `/static/countries/${slug}.${ext}`;
  const probe = new Image();
  probe.onload = () => onLoad(url);
  probe.onerror = () => loadBackdrop(slug, rest, onLoad, onFail);
  probe.src = url;
}

function showBackdrop(url) {
  if (url === backdropShown) return;
  const layers = Array.from(document.querySelectorAll('#country-bg .cb'));
  if (layers.length < 2) return;
  backdropShown = url;
  if (!url) { layers.forEach((el) => el.classList.remove('on', 'top')); return; }          // no country: the canvas fades out
  const current = layers.find((el) => el.classList.contains('on'));
  const next = layers.find((el) => el !== current) || layers[0];
  next.style.setProperty('--cb-image', `url("${url}")`);
  next.classList.add('top', 'on');                        // the new photo fades in over the old one (which stays fully visible underneath)
  setTimeout(() => {
    if (backdropShown !== url) return;
    if (current) current.classList.remove('on');
    next.classList.remove('top');
  }, reducedMotion.matches ? 0 : 480);
}

function setCountryBackdrop(country) {
  const slug = COUNTRY_SLUGS[country] || null;
  if (slug === backdropCountry) return;
  backdropCountry = slug;
  if (!slug) { showBackdrop(null); return; }
  loadBackdrop(slug, ['jpg', 'svg'], (url) => {
    if (backdropCountry !== slug) return; // the selection changed while the image was loading
    showBackdrop(url);
  }, () => { if (backdropCountry === slug) showBackdrop(null); });
}

function initBackdropVisibility() {
  const bg = $('country-bg');
  if (!bg) return;
  if (!('IntersectionObserver' in window)) { bg.classList.add('in-view'); return; }
  new IntersectionObserver(([entry]) => bg.classList.toggle('in-view', entry.isIntersecting), { rootMargin: '0px 0px -12% 0px' })
    .observe($('results-section'));
}

function renderEmpty(status) {
  setCountryBackdrop(null);
  const sub = status === 'budget' ? t('empty_budget') : status === 'incomplete' ? t('empty_incomplete') : t('empty_sub');
  resultsEl.innerHTML = `<div class="empty-state"><strong>${esc(t('empty_heading'))}</strong><p>${esc(sub)}</p></div>`;
}

function guestsShort(h) {
  const parts = [t('guests_adults_short', h.adults)];
  if (h.children) parts.push(t('guests_children_short', h.children));
  return parts.join(', ');
}

function guestsText(h) {
  const parts = [t('guests_adults', h.adults)];
  if (h.children) parts.push(t('guests_children', h.children));
  return parts.join(' · ');
}

function mealButtons(h) {
  return (h.available_meals || []).map((plan) => {
    const active = plan === h.meal_plan;
    const delta = (h.meal_totals && h.meal_totals[plan] !== undefined) ? h.meal_totals[plan] - h.total_price_kzt : 0;
    const tag = active ? ICON_CHECK : esc(`${delta >= 0 ? '+' : '−'}${Math.abs(Math.round(delta / 1000))}K`);
    const title = t(`meal_${plan}_title`);
    return `<button class="meal-btn${active ? ' active' : ''}" type="button" data-action="meal" data-hotel-id="${esc(h.id)}" data-meal="${esc(plan)}" title="${esc(title)}" aria-pressed="${active}">${esc(plan)} <span class="meal-delta">${tag}</span></button>`;
  }).join('');
}

function flexPills(h, scope) {
  return (h.flexible_dates || []).map((fd) => `
    <button type="button" class="flex-date-pill${fd.is_selected ? ' active' : ''}" data-action="flex" data-scope="${scope}"
      data-hotel-id="${esc(h.id)}" data-check-in="${esc(fd.check_in)}">
      <strong>${esc(shortDate(fd.check_in))} (${esc(weekdayShort(fd.check_in))}${fd.is_selected ? ` · ${esc(t('selected'))}` : ''})</strong>
      <span>${esc(kzt(fd.total_price_kzt))}</span>
    </button>`).join('');
}

// the guest asked for a day the route does not fly: say which departure the card shows instead
function dateNote(h) {
  if (!h.date_adjusted_from) return '';
  const day = (iso) => `${shortDate(iso)} (${weekdayShort(iso)})`;
  return `<small class="cfd-note">${esc(t('date_adjusted', day(h.date_adjusted_from), day(h.check_in)))}</small>`;
}

function cardHtml(h, index) {
  const f = h.flight;
  const badge = t(`badge_${h.badge}`) === `badge_${h.badge}` ? t('badge_recommended') : t(`badge_${h.badge}`);
  return `
    <div class="hotel-card-image">
      <img src="${esc(safeUrl(h.image_url) || PHOTO_FALLBACK)}" alt="${esc(h.hotel_name)}" loading="lazy" data-fallback="${PHOTO_FALLBACK}">
      <span class="hotel-badge">${esc(badge)}</span>
    </div>
    <div class="hotel-card-body">
      <div class="hotel-card-heading">
        <div>
          <h3>${esc(h.hotel_name)}</h3>
          <p>${esc(localCountryCity(h, state.lang))} · ${esc(h.stars)} ${ICON_STAR}</p>
        </div>
        <div class="rating-badge">${ICON_STAR} ${esc(h.rating)}</div>
      </div>
      <div class="hotel-flight-line">
        <span class="hfc-code">${esc(f.airline_code)}</span>
        <span class="hfl-text"><b>${esc(f.departure_airport)}</b> ${esc(f.departure_time)} – <b>${esc(f.arrival_airport)}</b> ${esc(f.arrival_time)} · ${esc(flightStops(f))}${f.duration ? ` · ${esc(fmtDuration(f.duration))}` : ''}</span>
        ${isLiveFlight(f) ? `<span class="hfc-badge hfc-badge-live">${esc(flightBadge(f))}</span>` : ''}
      </div>
      ${isLiveHotel(h) ? `<div class="hotel-rate-line"><span class="hfc-badge hfc-badge-live">${esc(hotelBadge(h))}</span></div>` : ''}
      <div class="card-flex-dates">
        <span class="cfd-label">${esc(t('flex_dates_label'))}</span>
        <div class="cfd-pills">${flexPills(h, 'card')}</div>
        ${dateNote(h)}
      </div>
      <div class="meal-selector">
        <span class="meal-selector-label">${esc(t('meal_selector_label'))}</span>
        <div class="meal-btns">${mealButtons(h)}</div>
      </div>
      <div class="price-box${h._loading ? ' is-loading' : ''}" aria-busy="${Boolean(h._loading)}">
        <small class="price-label">${esc(t('price_total_for', guestsShort(h)))}</small>
        <div class="price-main">
          <strong>${esc(kzt(h.total_price_kzt))}</strong>
          <span class="price-usd">(${esc(usd(h.total_price_usd))})</span>
          ${h._loading ? `<small class="price-updating">${esc(t('price_updating'))}</small>` : ''}
        </div>
      </div>
      <div class="card-actions">
        <button class="primary-cta card-book" type="button" data-action="book" data-hotel-id="${esc(h.id)}" ${h._loading ? 'disabled' : ''}>${esc(t('card_book_cta'))}</button>
        <button class="secondary-cta card-details" type="button" data-action="explore" data-hotel-id="${esc(h.id)}">${esc(t('explore_suites'))}</button>
      </div>
      ${hotellookLink(h)}
    </div>`;
}

function renderResults(items) {
  const resultCountries = new Set((items || []).map((i) => i.country));
  setCountryBackdrop(items && items[0] ? (resultCountries.size > 1 ? 'Europe' : items[0].country) : null);
  state.results = items || [];
  if (!state.results.length) { renderEmpty('awaiting'); renderStatus(); return; }
  resultsEl.replaceChildren(...state.results.map((h, i) => {
    const art = document.createElement('article');
    art.className = 'hotel-card';
    art.style.setProperty('--delay', `${i * 80}ms`);
    art.dataset.hotelId = h.id;
    art.innerHTML = cardHtml(h, i);
    return art;
  }));
  renderStatus();
}

function refreshCard(h) {
  const art = resultsEl.querySelector(`.hotel-card[data-hotel-id="${CSS.escape(h.id)}"]`);
  if (art) art.innerHTML = cardHtml(h, 0);
}

const findHotel = (id) => state.results.find((h) => h.id === id);

// ── repricing (all prices are computed on the server) ────────────────────────
function applyReprice(h, resp) {
  Object.assign(h, {
    check_in: resp.price.check_in, check_out: resp.price.check_out, meal_plan: resp.price.meal_plan,
    room_id: resp.price.room_id, hotel_price_kzt: resp.price.hotel_price_kzt, meal_price_kzt: resp.price.meal_price_kzt,
    flight_price_kzt: resp.price.flight_price_kzt, total_price_kzt: resp.price.total_price_kzt,
    total_price_usd: resp.price.total_price_usd, flight: resp.flight, flexible_dates: resp.flexible_dates,
    date_adjusted_from: resp.date_adjusted_from || null,
    meal_totals: resp.meal_totals,
  });
  const byId = new Map(resp.rooms.map((r) => [r.id, r]));
  h.rooms.forEach((room) => {
    const q = byId.get(room.id);
    if (q) { room.price_delta_kzt = q.price_delta_kzt; room.total_price_kzt = q.total_price_kzt; }
  });
}

async function reprice(h, patch) {
  const next = { meal_plan: h.meal_plan, room_id: h.room_id, check_in: h.check_in, ...patch };
  const seq = (h._seq = (h._seq || 0) + 1);
  h._loading = true;
  refreshCard(h);
  if (state.activeHotelId === h.id) renderHotelModal();
  try {
    const resp = await apiFetch('/api/v1/reprice', {
      method: 'POST',
      body: {
        hotel_id: h.id, check_in: next.check_in, nights: h.nights, adults: h.adults, children: h.children,
        children_ages: h.children_ages, meal_plan: next.meal_plan, room_id: next.room_id,
        departure_city: h.flight.departure_city,
      },
    });
    if (seq === h._seq) applyReprice(h, resp);
  } catch (err) {
    if (seq === h._seq) toast(errorMessage(err));
  } finally {
    if (seq === h._seq) {
      h._loading = false;
      refreshCard(h);
      if (state.activeHotelId === h.id) renderHotelModal();
    }
  }
}

resultsEl.addEventListener('click', (e) => {
  const btn = e.target.closest('[data-action]');
  if (!btn) return;
  const h = findHotel(btn.dataset.hotelId);
  if (!h) return;
  if (btn.dataset.action === 'explore') openHotelModal(h, btn);
  else if (btn.dataset.action === 'book') openBooking(h);
  else if (btn.dataset.action === 'meal' && btn.dataset.meal !== h.meal_plan) reprice(h, { meal_plan: btn.dataset.meal });
  else if (btn.dataset.action === 'flex' && btn.dataset.checkIn !== h.check_in) reprice(h, { check_in: btn.dataset.checkIn });
});

// ── hotel modal ──────────────────────────────────────────────────────────────
const hotelModal = $('hotel-modal');
const hotelContent = $('hotel-modal-content');

function roomHtml(room, h) {
  const lang = state.lang;
  const selected = room.id === h.room_id;
  const chips = [
    ...(room.amenities_included || []).map((a) => `<li class="room-amenity included"><span class="amenity-icon">${ICON_CHECK}</span>${esc(translateAmenity(a, lang))}</li>`),
    ...(room.amenities_excluded || []).map((a) => `<li class="room-amenity excluded">${esc(translateAmenity(a, lang))}</li>`),
  ].join('');
  const delta = room.price_delta_kzt;
  const status = selected ? { text: t('room_selected'), cls: 'is-selected' }
    : { text: `${delta >= 0 ? '+' : '\u2212'}${kzt(Math.abs(delta))}`, cls: delta > 0 ? 'is-up' : delta < 0 ? 'is-down' : '' };
  const photo = safeUrl((room.images || [])[0]) || PHOTO_FALLBACK;
  return `
    <div class="room-option${selected ? ' selected' : ''}" role="button" tabindex="0" data-room-id="${esc(room.id)}" aria-pressed="${selected}">
      <div class="room-option-main">
        <strong class="room-name">${esc(getRoomName(room, lang))}</strong>
        <span class="room-meta">${esc(room.sqm)} ${state.lang === 'kk' ? 'м²' : 'm²'} · ${esc(formatBedType(room.bed_type, lang))} · ${esc(formatCapacity(room.capacity, lang))}</span>
        <span class="room-desc">${esc(getRoomDescription(room, lang))}</span>
        <ul class="room-amenity-list">${chips}</ul>
      </div>
      <div class="room-option-side">
        <span class="room-price ${status.cls}">${esc(status.text)}</span>
        <button type="button" class="zoomable room-zoom" data-caption="${esc(getRoomName(room, lang))} · ${esc(h.hotel_name)}" aria-label="${esc(t('zoom_photo'))}">
          <img class="room-photo" src="${esc(photo)}" alt="${esc(getRoomName(room, lang))}" loading="lazy" data-fallback="${PHOTO_FALLBACK}">
          ${ZOOM_ICON}
        </button>
      </div>
    </div>`;
}

function renderHotelModal() {
  const h = findHotel(state.activeHotelId);
  if (!h) return;
  const scrollTop = hotelContent.scrollTop;
  const f = h.flight;
  const gallery = (h.gallery_images && h.gallery_images.length ? h.gallery_images : [h.image_url]).map(safeUrl).filter(Boolean);
  const pros = pickLang(h, 'pros') || [];
  const cons = pickLang(h, 'cons') || [];
  const amenities = (h.amenities || []).map((a) => localHotelAmenity(a, state.lang)).join(', ');
  const spec = (title, text) => `<div class="hotel-spec-card"><span class="hotel-spec-title">${esc(title)}</span><span class="hotel-spec-desc">${esc(text)}</span></div>`;
  hotelContent.innerHTML = `
    <div class="detail-head">
      <div>
        <span class="eyebrow cyan">${esc(t(`badge_${h.badge}`) === `badge_${h.badge}` ? t('badge_recommended') : t(`badge_${h.badge}`))}</span>
        <h2>${esc(h.hotel_name)}</h2>
        <p>${esc(localCountryCity(h, state.lang))} · ${esc(h.stars)} ${ICON_STAR} · ${ICON_STAR} ${esc(h.rating)} (${esc(fmtNum.format(h.reviews_count))})</p>
      </div>
      <button class="icon-button close-button" type="button" data-close-modal="hotel-modal" aria-label="${esc(t('close_label'))}">×</button>
    </div>
    <div class="detail-layout">
      <div>
        <div class="room-gallery">
          <button type="button" class="zoomable main-zoom" data-caption="${esc(h.hotel_name)}" aria-label="${esc(t('zoom_photo'))}">
            <img id="hotel-main-image" src="${esc(gallery[0] || PHOTO_FALLBACK)}" alt="${esc(h.hotel_name)}" data-fallback="${PHOTO_FALLBACK}">
            ${ZOOM_ICON}
          </button>
          <div class="gallery-thumbs">
            ${gallery.map((img, i) => `<button type="button" class="gallery-thumb${i === 0 ? ' active' : ''}" data-gallery-img="${esc(img)}"><img src="${esc(img)}" alt="${esc(h.hotel_name)} ${i + 1}" data-fallback="${PHOTO_FALLBACK}"></button>`).join('')}
          </div>
        </div>
        <div class="modal-flight-box">
          <div class="modal-flight-box-title"><span>${esc(t('modal_flight_title'))}</span><span class="hfc-badge${isLiveFlight(f) ? ' hfc-badge-live' : ''}">${esc(flightBadge(f))}</span></div>
          <div class="mfb-row"><span>${esc(f.airline)} (${esc(f.airline_code)}) · ${esc(f.flight_number_outbound)}${f.aircraft ? ` · ${esc(f.aircraft)}` : ''}</span><span class="mfb-accent">${f.duration ? `${esc(fmtDuration(f.duration))} (${esc(flightStops(f))})` : esc(flightStops(f))}</span></div>
          <div class="mfb-sub">${esc(localCity(f.departure_city, state.lang))} (${esc(f.departure_airport)}) ${esc(f.departure_time)} – ${esc(localCity(f.arrival_city, state.lang))} (${esc(f.arrival_airport)}) ${esc(f.arrival_time)} · ${esc(f.departure_date)}</div>
          <div class="mfb-sub">${esc(t('return_flight'))}: ${esc(f.arrival_airport)} – ${esc(f.departure_airport)} · ${esc(f.return_date)} (${esc(f.return_departure_time)} – ${esc(f.return_arrival_time)})</div>
          ${f.baggage ? `<div class="mfb-sub">${esc(fmtBaggage(f.baggage))}</div>` : ''}
        </div>
        <div class="modal-flight-box">
          <div class="modal-flight-box-title"><span>${esc(t('modal_flex_title'))}</span><small>${esc(t('modal_flex_sub'))}</small></div>
          <div class="modal-flex-dates">${flexPills(h, 'modal')}</div>
          ${dateNote(h)}
        </div>
        <p class="detail-summary">${esc(pickLang(h, 'summary'))}</p>
        <div class="info-box">
          <strong>${esc(t('modal_highlights'))}</strong>
          <ul>${pros.map((p) => `<li>${esc(p)}</li>`).join('')}</ul>
        </div>
        <div class="info-box">
          <strong>${esc(t('modal_considerations'))}</strong>
          <ul>${cons.map((p) => `<li>${esc(p)}</li>`).join('')}</ul>
        </div>
      </div>
      <div>
        <div class="hotel-spec-grid">
          ${spec(t('spec_beach'), h.distance_beach_m >= 100000 ? pickLang(h, 'beach') : `${h.distance_beach_m === 0 ? t('beach_front') : t('beach_dist', h.distance_beach_m)} · ${pickLang(h, 'beach')}`)}
          ${spec(t('spec_board'), `${h.meal_plan} — ${t(`meal_${h.meal_plan}_title`)}`)}
          ${spec(t('spec_children'), pickLang(h, 'children'))}
          ${spec(t('spec_location'), t('location_text', h.distance_center_km, h.airport_code))}
          <div class="hotel-spec-card hotel-spec-wide"><span class="hotel-spec-title">${esc(t('spec_facilities'))}</span><span class="hotel-spec-desc">${esc(amenities)}</span></div>
          ${(h.tags && h.tags.length) ? `<div class="hotel-spec-card hotel-spec-wide"><span class="hotel-spec-title">${esc(t('spec_tags'))}</span><span class="hotel-spec-desc">${esc(h.tags.map((x) => localTag(x, state.lang)).join(' · '))}</span></div>` : ''}
        </div>
        <div class="room-list-head"><h3>${esc(t('modal_rooms_title'))}</h3><span>${esc(h.rooms.length)} ${esc(t('modal_categories'))}</span></div>
        <div class="room-list">${h.rooms.map((r) => roomHtml(r, h)).join('')}</div>
      </div>
    </div>
    <div class="detail-footer">
      <div>
        <small>${esc(t('modal_total_label'))}</small>
        <strong>${h._loading ? esc(t('price_updating')) : `${esc(kzt(h.total_price_kzt))} (${esc(usd(h.total_price_usd))})`}</strong>
      </div>
      <button class="primary-cta" type="button" data-action="book" ${h._loading ? 'disabled' : ''}>${esc(t('modal_reserve_btn'))}</button>
      ${hotellookLink(h)}
    </div>`;
  hotelContent.scrollTop = scrollTop;
}

function openHotelModal(h, opener) {
  state.activeHotelId = h.id;
  renderHotelModal();
  Modals.open(hotelModal);
  if (opener) Modals.openers.set(hotelModal, opener);
}

hotelContent.addEventListener('click', (e) => {
  const h = findHotel(state.activeHotelId);
  if (!h) return;
  const zoom = e.target.closest('.zoomable');
  if (zoom) {  // never selects the room behind the photo
    const img = zoom.querySelector('img');
    openLightbox(img.currentSrc || img.src, zoom.dataset.caption || img.alt, zoom);
    return;
  }
  const thumb = e.target.closest('.gallery-thumb');
  if (thumb) {
    $('hotel-main-image').src = thumb.dataset.galleryImg;
    hotelContent.querySelectorAll('.gallery-thumb').forEach((n) => n.classList.toggle('active', n === thumb));
    return;
  }
  const room = e.target.closest('.room-option');
  if (room) { if (room.dataset.roomId !== h.room_id) reprice(h, { room_id: room.dataset.roomId }); return; }
  const flex = e.target.closest('[data-action="flex"]');
  if (flex) { if (flex.dataset.checkIn !== h.check_in) reprice(h, { check_in: flex.dataset.checkIn }); return; }
  if (e.target.closest('[data-action="book"]')) openBooking(h);
});

hotelContent.addEventListener('keydown', (e) => {
  if ((e.key === 'Enter' || e.key === ' ') && e.target.classList && e.target.classList.contains('room-option')) {
    e.preventDefault();
    e.target.click();
  }
});

// ── lightbox ─────────────────────────────────────────────────────────────────
const lightbox = $('lightbox');
function openLightbox(src, caption, opener) {
  const img = $('lightbox-img');
  delete img.dataset.fellBack;
  img.src = src || PHOTO_FALLBACK;
  img.alt = caption || '';
  $('lightbox-caption').textContent = caption || '';
  Modals.open(lightbox);
  if (opener) Modals.openers.set(lightbox, opener);
}

// ── booking ──────────────────────────────────────────────────────────────────
const bookingModal = $('booking-modal');
const bookingForm = $('booking-form');
const bookingError = $('booking-error');
const bookingSubmit = $('booking-submit');

function showBookingError(text) {
  bookingError.textContent = text;
  bookingError.classList.toggle('hidden', !text);
}

function renderBookingSummary() {
  const h = findHotel(state.activeHotelId);
  if (!h) return;
  const room = h.rooms.find((r) => r.id === h.room_id) || h.rooms[0];
  const f = h.flight;
  $('booking-summary').innerHTML = `
    <strong>${esc(h.hotel_name)}</strong> · ${esc(localCountryCity(h, state.lang))}<br>
    ${esc(t('booking_summary_room'))}: <em>${esc(getRoomName(room, state.lang))}</em> · ${esc(h.meal_plan)}<br>
    ${esc(t('booking_summary_flight'))}: ${esc(f.airline)} ${esc(f.departure_airport)} – ${esc(f.arrival_airport)} · ${esc(h.check_in)} – ${esc(h.check_out)}<br>
    ${esc(guestsText(h))}<br>
    ${esc(t('booking_summary_total'))}: <span class="booking-total">${esc(kzt(h.total_price_kzt))} (${esc(usd(h.total_price_usd))})</span>`;
}

function openBooking(h) {
  state.activeHotelId = h.id; // keep the hotel selected while the details modal is closed
  Modals.close(hotelModal);
  state.activeHotelId = h.id;
  renderBookingSummary();
  showBookingError('');
  $('booking-consent-row').classList.remove('invalid');
  $('booking-form-view').classList.remove('hidden');
  $('booking-success').classList.add('hidden');
  $('passport-open').classList.add('hidden');
  $('passport-optional').classList.add('hidden');
  $('passport-note').classList.add('hidden');
  state.passportLead = null;
  bookingSubmit.disabled = false;
  prefillPassports();
  prefillComment();
  Modals.open(bookingModal);
}

// Passport readiness: prefilled from what the guest already said in the chat, always optional.
function prefillPassports() {
  const known = state.slots && state.slots.has_valid_passports;
  const value = known === true ? 'yes' : known === false ? 'no' : 'unknown';
  const radio = bookingForm.querySelector(`input[name="passports"][value="${value}"]`);
  if (radio) radio.checked = true;
  $('passport-notes').value = (state.slots && state.slots.passport_notes) || '';
}

// The guest's chat clarifications (meals, rooms, departure, passports, budget...) go into the request as an editable note.
function prefillComment() {
  const text = state.leadComment || '';
  $('booking-comment').value = text;
  $('booking-comment-hint').classList.toggle('hidden', !text);
}

function passportPayload() {
  const choice = (bookingForm.querySelector('input[name="passports"]:checked') || {}).value;
  const notes = $('passport-notes').value.trim();
  return {
    has_valid_passports: choice === 'yes' ? true : choice === 'no' ? false : null,
    passport_notes: notes || null,
  };
}

$('modal-close').addEventListener('click', () => Modals.close(bookingModal));
$('success-close').addEventListener('click', () => Modals.close(bookingModal));

AltolitePhone.attach($('guest-phone'));   // +7 (7XX) XXX-XX-XX; 7083252520 / 87083252520 / +77083252520 all become the same number

$('booking-consent').addEventListener('change', () => {
  $('booking-consent-row').classList.remove('invalid');
  if ($('booking-consent').checked && bookingError.textContent === t('booking_consent_required')) showBookingError('');
});

bookingForm.addEventListener('submit', async (e) => {
  e.preventDefault();
  const h = findHotel(state.activeHotelId);
  if (!h || bookingSubmit.disabled) return;
  const name = $('guest-name').value.trim();
  const phone = $('guest-phone').value.trim();
  if (name.length < 2) { showBookingError(t('booking_invalid_name')); return; }
  const phoneDigits = AltolitePhone.toDigits(phone);
  if (!phoneDigits) {
    $('guest-phone').setAttribute('aria-invalid', 'true');
    showBookingError(t('booking_invalid_phone'));
    $('guest-phone').focus({ preventScroll: true });
    return;
  }
  if (!$('booking-consent').checked) {                    // the consent to the Privacy Policy is mandatory (/privacy opens in a new tab)
    $('booking-consent-row').classList.add('invalid');
    showBookingError(t('booking_consent_required'));
    $('booking-consent-row').scrollIntoView({ block: 'center', behavior: 'smooth' });   // clear of the sticky submit button on phones
    $('booking-consent').focus({ preventScroll: true });
    return;
  }
  showBookingError('');
  const label = bookingSubmit.querySelector('[data-i18n]');
  bookingSubmit.disabled = true;
  bookingSubmit.setAttribute('aria-busy', 'true');
  if (label) label.textContent = t('booking_sending');
  try {
    const res = await apiFetch('/api/leads', {
      method: 'POST',
      body: {
        client_name: name, phone: '+' + phoneDigits, hotel_id: h.id, nights: h.nights, adults: h.adults, children: h.children,
        children_ages: h.children_ages, meal_plan: h.meal_plan, check_in: h.check_in,
        departure_city: h.flight.departure_city, room_id: h.room_id, ...passportPayload(), website: $('guest-website').value, privacy_consent: $('booking-consent').checked,
        ...($('booking-comment').value.trim() ? { comment: $('booking-comment').value.trim().slice(0, 500) } : {}),
      },
    });
    // Success is shown only after the server answered 200 and stored the request.
    $('booking-success-text').textContent = t('booking_success_ref', kzt(res.total_price_kzt));
    $('booking-form-view').classList.add('hidden');
    $('booking-success').classList.remove('hidden');
    const guests = Math.max(1, (h.adults || 1) + (h.children || 0));
    // A repeated request has no fresh token; the one this tab already holds for the same lead still works.
    const token = res.upload_token || (String(tabStore.get(LAST_LEAD_ID)) === String(res.lead_id) ? tabStore.get(LAST_LEAD_TOKEN) : null);
    state.passportLead = token ? { id: res.lead_id, token, guests, name: name } : null;
    $('passport-open').classList.toggle('hidden', !state.passportLead);
    $('passport-optional').classList.toggle('hidden', !state.passportLead);
    $('passport-note').classList.toggle('hidden', !!state.passportLead);
    if (state.passportLead) saveLastLead(state.passportLead);
    bookingForm.reset();
    prefillPassports();
  } catch (err) {
    showBookingError(errorMessage(err));
    bookingSubmit.disabled = false;
  } finally {
    bookingSubmit.removeAttribute('aria-busy');
    if (label) label.textContent = t('booking_cta');
  }
});


// ── optional passport form after the request (IIN, travellers, scans) ───────
const passportModal = $('passport-modal');

function storedLead() {
  const id = tabStore.get(LAST_LEAD_ID); const token = tabStore.get(LAST_LEAD_TOKEN);
  if (!id || !token) return null;
  return { id: Number(id), token, guests: Math.max(1, Number(tabStore.get(LAST_LEAD_GUESTS)) || 1), name: '' };
}
function saveLastLead(lead) {
  tabStore.set(LAST_LEAD_ID, String(lead.id)); tabStore.set(LAST_LEAD_TOKEN, lead.token); tabStore.set(LAST_LEAD_GUESTS, String(lead.guests));
  renderPassportResume();
}
function clearLastLead() {
  tabStore.remove(LAST_LEAD_ID); tabStore.remove(LAST_LEAD_TOKEN); tabStore.remove(LAST_LEAD_GUESTS);
  renderPassportResume();
}
// A strip under the chat: the way back to the passport form after the booking window was closed or the page reloaded.
function renderPassportResume() {
  const lead = storedLead();
  const box = $('passport-resume');
  box.classList.toggle('hidden', !lead);
  if (lead) box.querySelector('.passport-resume-text').textContent = t('pp_resume');
}
async function restorePassportEntry() {
  const lead = storedLead();
  renderPassportResume();
  if (!lead) return;
  try {   // the server checks the upload token; a stale one (or details already sent) removes the strip
    const res = await apiFetch(`/api/leads/${lead.id}/passport-status`, { headers: { 'X-Upload-Token': lead.token } });
    if (res.passport_data_sent) clearLastLead();
    else if (res.guests && res.guests !== lead.guests) tabStore.set(LAST_LEAD_GUESTS, String(res.guests));
  } catch (err) {
    if (err && err.status === 404) clearLastLead();      // unknown lead or wrong token; other errors keep the strip
  }
}
$('passport-resume-btn').addEventListener('click', () => {
  const lead = storedLead();
  if (!lead) return;
  state.passportLead = lead;
  renderPassportForm();
  showPassportConfirm(false);
  Modals.open(passportModal);
});

const PP_FIELDS = ['last_name', 'first_name', 'birth_date', 'passport_number', 'passport_issue_date', 'passport_expiry_date', 'citizenship'];
const PP_LABELS = { last_name: 'pp_last_name', first_name: 'pp_first_name', birth_date: 'pp_birth', passport_number: 'pp_number', passport_issue_date: 'pp_issue', passport_expiry_date: 'pp_expiry', citizenship: 'pp_citizenship' };
const PP_DATES = ['birth_date', 'passport_issue_date', 'passport_expiry_date'];

function maskDate(value) {
  const d = String(value).replace(/\D/g, '').slice(0, 8);
  return [d.slice(0, 2), d.slice(2, 4), d.slice(4, 8)].filter(Boolean).join('.');
}
function showPassportError(text) {
  const el = $('pp-error'); el.textContent = text; el.classList.toggle('hidden', !text);
}
const ppDraftKey = () => (state.passportLead ? `lead_passport_draft_${state.passportLead.id}` : null);

function readPassportForm() {
  return {
    iin: $('pp-iin').value,
    city: $('pp-city').value,
    tourists: [...document.querySelectorAll('[data-pp-tourist]')].map((box) => {
      const row = {}; box.querySelectorAll('[data-pp]').forEach((inp) => { row[inp.dataset.pp] = inp.value; }); return row;
    }),
  };
}
function savePassportDraft() {
  const key = ppDraftKey(); if (!key) return;
  try { sessionStorage.setItem(key, JSON.stringify(readPassportForm())); } catch (_) { /* storage unavailable: the form still works */ }
}
function loadPassportDraft() {
  const key = ppDraftKey(); if (!key) return null;
  try { const raw = sessionStorage.getItem(key); return raw ? JSON.parse(raw) : null; } catch (_) { return null; }
}
function clearPassportDraft() {
  const key = ppDraftKey(); if (!key) return;
  try { sessionStorage.removeItem(key); } catch (_) { /* ignore */ }
}
function passportIsDirty() {
  if ($('passport-form-view').classList.contains('hidden')) return false;   // already sent
  if ($('pp-iin').value.trim() || $('pp-city').value.trim()) return true;
  return [...document.querySelectorAll('[data-pp]')].some((inp) => inp.value.trim() !== (inp.dataset.pp === 'citizenship' ? t('pp_citizenship_default') : ''));
}
function showPassportConfirm(show) {
  const layer = $('pp-confirm');
  layer.classList.toggle('hidden', !show);
  document.querySelector('.passport-modal').toggleAttribute('inert', show);
  if (show) $('pp-confirm-stay').focus({ preventScroll: true });
  else if (Modals.isOpen(passportModal)) $('pp-close').focus({ preventScroll: true });
}
function closePassportNow() {
  showPassportConfirm(false);
  Modals.close(passportModal);
}
function requestClosePassport() {
  if (passportIsDirty()) { showPassportConfirm(true); return; }
  clearPassportDraft();
  closePassportNow();
}
function passportEscape() {
  if (!$('pp-confirm').classList.contains('hidden')) { showPassportConfirm(false); return; }   // Esc backs out of the question
  if (passportIsDirty()) return;                                                              // typing started: Esc is ignored
  closePassportNow();
}

function renderPassportForm() {
  const guests = state.passportLead ? state.passportLead.guests : 1;
  $('pp-tourists').innerHTML = Array.from({ length: guests }, (_, n) => `
    <fieldset class="pp-tourist" data-pp-tourist>
      <h3>${esc(t('pp_tourist', n + 1))}</h3>
      <div class="pp-grid">${PP_FIELDS.map((f) => {
        const isDate = PP_DATES.includes(f);
        const attrs = isDate ? `inputmode="numeric" maxlength="10" placeholder="${esc(t('pp_date_ph'))}"` : f === 'passport_number' ? 'maxlength="12" autocapitalize="characters"' : 'maxlength="60"';
        const value = f === 'citizenship' ? esc(t('pp_citizenship_default')) : '';
        return `<label><span>${esc(t(PP_LABELS[f]))}</span><input data-pp="${f}" autocomplete="off" value="${value}" ${attrs}></label>`;
      }).join('')}</div>
    </fieldset>`).join('');
  $('pp-iin').value = ''; $('pp-city').value = '';
  const draft = loadPassportDraft();
  if (draft) {
    $('pp-iin').value = String(draft.iin || '').replace(/[^\d\s-]/g, '').slice(0, 14);
    $('pp-city').value = String(draft.city || '').slice(0, 60);
    document.querySelectorAll('[data-pp-tourist]').forEach((box, n) => {
      const row = (draft.tourists || [])[n] || {};
      box.querySelectorAll('[data-pp]').forEach((inp) => {
        if (typeof row[inp.dataset.pp] === 'string') inp.value = PP_DATES.includes(inp.dataset.pp) ? maskDate(row[inp.dataset.pp]) : row[inp.dataset.pp].slice(0, 60);
      });
    });
  }
  showPassportError('');
  $('passport-form-view').classList.remove('hidden'); $('passport-done').classList.add('hidden');
}

$('passport-open').addEventListener('click', () => {
  if (!state.passportLead) return;
  renderPassportForm();
  showPassportConfirm(false);
  Modals.open(passportModal);
});
$('pp-confirm-stay').addEventListener('click', () => showPassportConfirm(false));
$('pp-confirm-leave').addEventListener('click', () => { clearPassportDraft(); closePassportNow(); });
$('pp-tourists').addEventListener('input', (e) => {
  if (e.target.matches('[data-pp$="_date"]')) e.target.value = maskDate(e.target.value);
  e.target.removeAttribute('aria-invalid');
  savePassportDraft();
});
$('pp-iin').addEventListener('input', (e) => { e.target.value = e.target.value.replace(/[^\d\s-]/g, ''); e.target.removeAttribute('aria-invalid'); savePassportDraft(); });
$('pp-city').addEventListener('input', savePassportDraft);

$('passport-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  const lead = state.passportLead; if (!lead) return;
  showPassportError('');
  const iin = $('pp-iin').value.replace(/\D/g, '');
  if (iin && iin.length !== 12) { $('pp-iin').setAttribute('aria-invalid', 'true'); showPassportError(t('pp_err_iin')); $('pp-iin').focus({ preventScroll: true }); return; }
  const tourists = [];
  const blocks = [...document.querySelectorAll('[data-pp-tourist]')];
  for (let i = 0; i < blocks.length; i += 1) {
    const row = {}; blocks[i].querySelectorAll('[data-pp]').forEach((inp) => { row[inp.dataset.pp] = inp.value.trim(); });
    const filled = PP_FIELDS.filter((f) => f !== 'citizenship').some((f) => row[f]);
    if (!filled) continue;                                          // an untouched traveller block is simply skipped
    const missing = PP_FIELDS.filter((f) => !row[f]);
    if (missing.length) { blocks[i].querySelector(`[data-pp="${missing[0]}"]`).setAttribute('aria-invalid', 'true'); showPassportError(t('pp_err_traveller', i + 1)); blocks[i].querySelector(`[data-pp="${missing[0]}"]`).focus({ preventScroll: true }); return; }
    const badDate = PP_DATES.find((f) => !/^\d{2}\.\d{2}\.\d{4}$/.test(row[f]));
    if (badDate) { blocks[i].querySelector(`[data-pp="${badDate}"]`).setAttribute('aria-invalid', 'true'); showPassportError(t('pp_err_date', i + 1)); blocks[i].querySelector(`[data-pp="${badDate}"]`).focus({ preventScroll: true }); return; }
    tourists.push(row);
  }
  const city = $('pp-city').value.trim();
  if (!tourists.length && !iin && !city) { showPassportError(t('pp_err_traveller', 1)); return; }
  const submit = $('pp-submit'); const label = submit.querySelector('[data-i18n]');
  submit.disabled = true; submit.setAttribute('aria-busy', 'true'); if (label) label.textContent = t('pp_sending');
  const headers = { 'X-Upload-Token': lead.token };
  try {
    // Text data only: the site never asks for photos or scans of documents (a manager takes those in WhatsApp).
    await apiFetch(`/api/leads/${lead.id}/tourists`, { method: 'POST', headers, body: { customer_iin: iin || null, customer_address: city || null, ...(tourists.length ? { tourists } : {}) } });
    clearPassportDraft();
    clearLastLead();
    $('passport-form-view').classList.add('hidden'); $('passport-done').classList.remove('hidden');
    $('passport-open').classList.add('hidden');
    $('passport-optional').classList.add('hidden');
  } catch (err) {
    showPassportError(errorMessage(err));
  } finally {
    submit.disabled = false; submit.removeAttribute('aria-busy'); if (label) label.textContent = t('pp_submit');
  }
});


// ── Spline hero (optional, lazy, silent fallback) ────────────────────────────
function initSplineHeroScene() {
  const container = $('hero-spline-container');
  if (!container || window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  const observer = new IntersectionObserver((entries) => {
    if (!entries[0].isIntersecting) return;
    observer.disconnect();
    import('https://unpkg.com/@splinetool/runtime@1.9.59/build/runtime.js')
      .then(({ Application }) => {
        const canvas = document.createElement('canvas');
        canvas.className = 'spline-canvas';
        container.replaceChildren(canvas);
        return new Application(canvas).load('https://prod.spline.design/6Wq1Q7YGyM-iab9i/scene.splinecode');
      })
      .catch(() => { container.innerHTML = '<div class="spline-placeholder-fallback"></div>'; });
  }, { rootMargin: '100px' });
  observer.observe(container);
}

// ── boot ─────────────────────────────────────────────────────────────────────
async function init() {
  state.lang = initialLang();
  applyStaticI18n();
  renderEmpty('awaiting');
  renderStatus();
  initBackdropVisibility();
  initSplineHeroScene();

  try {
    const meta = await apiFetch('/api/v1/meta');
    state.prompts = meta.prompts || state.prompts;
    $('hero-hotels-count').textContent = meta.hotels_total;
    $('hero-countries-count').textContent = meta.countries.length;
  } catch (_) { /* decorative data; the chat still works */ }
  renderPrompts();

  welcomeEl = addMessage('assistant', t('welcome_msg'));   // the greeting is not stored in the session; always first
  try {
    const session = await apiFetch(`/api/agent/session?lang=${state.lang}`);   // always 200, even without a cookie
    if (session.exists) {
      (session.messages || []).forEach((m) => addMessage(m.role, m.content));
      state.slots = session.slots;
      state.leadComment = session.lead_comment || null;
      if (session.state === 'COMPLETE' && session.hotels && session.hotels.length) {
        state.lastStatus = 'complete';
        renderResults(session.hotels);
      }
      store.set(SESSION_HINT_KEY, '1');
    } else {
      clearLastLead();                                 // no conversation on the server (reset or expired): no strip from an old request either
      if (store.get(SESSION_HINT_KEY)) {
        store.remove(SESSION_HINT_KEY);                // the old session expired on the server
        addMessage('assistant', t('session_expired'));
      }
    }
  } catch (_) { /* start fresh */ }
  renderStatus();
  restorePassportEntry();
}

init();
