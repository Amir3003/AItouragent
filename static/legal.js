// Legal pages: keep the language in sync with the main site (same localStorage key as app.js).
(function () {
  var KEY = 'altolite_ai_lang';
  var LANGS = ['ru', 'kk', 'en'];
  function get() { try { return window.localStorage.getItem(KEY); } catch (e) { return null; } }
  function set(v) { try { window.localStorage.setItem(KEY, v); } catch (e) { /* private mode */ } }
  var params = new URLSearchParams(window.location.search);
  var asked = (params.get('lang') || '').toLowerCase();
  if (LANGS.indexOf(asked) !== -1) {
    set(asked);                                                   // the language of this page becomes the site language
  } else {
    var saved = get();                                            // no ?lang: open the page in the language chosen on the site
    if (saved && LANGS.indexOf(saved) !== -1 && saved !== document.documentElement.lang) {
      params.set('lang', saved);
      window.location.replace(window.location.pathname + '?' + params.toString());
      return;
    }
  }
  var lang = document.documentElement.lang;
  document.querySelectorAll('.lp-lang').forEach(function (a) {
    a.addEventListener('click', function () { set(a.dataset.lang); });
  });
  document.querySelectorAll('[data-legal]').forEach(function (a) { a.href = '/' + a.dataset.legal + '?lang=' + lang; });
})();
