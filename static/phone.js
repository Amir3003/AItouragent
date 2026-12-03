/* Kazakhstan / CIS phone helper shared by the site and /admin. The same rules as validators.py:
   7083252520 / 87083252520 / +77083252520 / 7 (708) 325-25-20  ->  +7 (708) 325-25-20  ->  +7 708 325 25 20 */
(function (root) {
  'use strict';

  function digitsOf(value) { return String(value == null ? '' : value).replace(/\D/g, ''); }

  /* Splits what the field holds into { intl, national }: for Kazakhstan/Russia `national` is the 0..10 digits after +7;
     for another country code (+998 …) `intl` holds all the digits. */
  function parse(value) {
    const raw = String(value == null ? '' : value).trim();
    let d = digitsOf(raw);
    if (raw.startsWith('+') && !raw.startsWith('+7') && !raw.startsWith('+ 7')) {
      return { intl: d.slice(0, 15), national: '' };
    }
    if (raw.startsWith('+7') || raw.startsWith('+ 7')) d = d.slice(1);               // the "+7" we (or the browser) put in front
    else if (d.length >= 11 && (d[0] === '7' || d[0] === '8')) d = d.slice(1);        // 87083252520 / 77083252520
    else if (d.length === 1 && (d === '7' || d === '8')) d = '';                      // first typed digit is the country code
    if (d && '012'.includes(d[0])) d = '7' + d;                                        // typed "7083…": the 7 was the number, not the code
    return { intl: '', national: d.slice(0, 10) };
  }

  /* "+7 (708) 325-25-20", progressively while typing. */
  function mask(value, deleting) {
    const p = parse(value);
    if (p.intl) return '+' + p.intl;
    const n = p.national;
    if (!n) return deleting || !digitsOf(value) ? '' : '+7 (';                         // "7"/"8" typed first = country code
    let out = '+7 (' + n.slice(0, 3);
    if (n.length > 3) out += ') ' + n.slice(3, 6);
    if (n.length > 6) out += '-' + n.slice(6, 8);
    if (n.length > 8) out += '-' + n.slice(8, 10);
    return out;
  }

  /* Full international digits, e.g. "77083252520"; '' when the number is not complete. */
  function toDigits(value) {
    const p = parse(value);
    if (p.intl) return p.intl.length >= 10 ? p.intl : '';
    return p.national.length === 10 && '3456789'.includes(p.national[0]) ? '7' + p.national : '';
  }

  function isValid(value) { return toDigits(value) !== ''; }

  /* "+7 708 325 25 20" — the same display format the server stores. */
  function display(value) {
    const d = toDigits(value) || digitsOf(value);
    if (d.length === 11 && d[0] === '7') return `+7 ${d.slice(1, 4)} ${d.slice(4, 7)} ${d.slice(7, 9)} ${d.slice(9, 11)}`;
    if (d.length === 11 && d[0] === '8') return display('7' + d.slice(1));
    if (d.length === 10) return display('7' + d);
    return d ? '+' + d : '';
  }

  /* Binds the mask to an <input>: handles typing, paste and browser autofill (the whole number arrives at once). */
  function attach(input, opts) {
    const onInvalid = opts && opts.onInput;
    input.addEventListener('input', (e) => {
      const masked = mask(input.value, !!(e && e.inputType && e.inputType.startsWith('delete')));
      if (masked !== input.value) input.value = masked;
      input.removeAttribute('aria-invalid');
      if (onInvalid) onInvalid();
    });
  }

  const api = { parse, mask, toDigits, isValid, display, attach };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  root.AltolitePhone = api;
})(typeof window !== 'undefined' ? window : globalThis);
