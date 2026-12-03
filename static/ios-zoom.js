/* iOS Safari: put the page back to 100% after a field loses focus.
 *
 * The real cause of the focus zoom is fixed in CSS (fields are 16px). This is the safety net for the cases
 * CSS cannot reach (a field added later, a keyboard that changes the layout viewport): if focusing a field
 * left the page zoomed in, and nothing else has focus now, the zoom is reset once.
 * A page the visitor had pinch-zoomed before touching a field is left alone, and `user-scalable` is never
 * switched off for good: the viewport tag is only tightened for a moment and then restored.
 * Shared by the site and /admin. */
(function () {
  'use strict';
  var vv = window.visualViewport;
  var ua = navigator.userAgent || '';
  var ios = /iP(hone|ad|od)/.test(ua) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
  if (!ios || !vv) return;

  var FIELD = 'input, textarea, select';
  var scaleBefore = 1;      // zoom of the page when the visitor entered the first field
  var resetting = false;

  function isField(el) {
    return !!el && el.nodeType === 1 && el.matches(FIELD);
  }

  document.addEventListener('focusin', function (e) {
    // moving from one field to the next keeps the scale of the first entry
    if (isField(e.target) && !isField(e.relatedTarget)) scaleBefore = vv.scale || 1;
  }, true);

  function resetZoom() {
    var meta = document.querySelector('meta[name="viewport"]');
    if (!meta || resetting) return;
    resetting = true;
    var original = meta.getAttribute('content') || 'width=device-width, initial-scale=1';
    var y = window.pageYOffset;
    meta.setAttribute('content', original + ', maximum-scale=1');
    window.setTimeout(function () {
      meta.setAttribute('content', original);        // zoom by hand works again
      window.scrollTo(0, y);                         // no jump of the page
      resetting = false;
    }, 120);
  }

  document.addEventListener('focusout', function (e) {
    if (!isField(e.target)) return;
    // wait for the focus to land elsewhere (next field, a button) before deciding
    window.setTimeout(function () {
      if (isField(document.activeElement)) return;
      if ((vv.scale || 1) > 1.01 && scaleBefore <= 1.01) resetZoom();
    }, 150);
  }, true);
})();
