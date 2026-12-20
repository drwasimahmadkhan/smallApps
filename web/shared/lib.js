/*
 * smallApps shared helpers (UMD).
 * Works in the browser as window.SmallLib and in Node via require().
 * Pure functions only: no DOM access here, so everything is unit-testable.
 */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.SmallLib = factory();
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  /** Error shown to the user as a friendly message instead of a crash. */
  class InputError extends Error {
    constructor(message) { super(message); this.name = 'InputError'; }
  }

  function fail(message) { throw new InputError(message); }

  /**
   * A label made fit to start a sentence: "the date on line 3" -> "The date on line 3".
   * A one-letter name ("a", "x") or a word with its own capitals ("pH", "eBay") is kept as written.
   */
  function sentence(s) {
    const t = s === undefined || s === null || s === '' ? 'Value' : String(s);
    const word = t.split(' ')[0];
    if (word.length < 2 || /[A-Z]/.test(word.slice(1))) return t;
    return t.charAt(0).toUpperCase() + t.slice(1);
  }

  // Plain decimal: optional sign, digits with an optional decimal point, and an
  // optional exponent (converter apps rely on "1e300" and "3.6e2"). Commas are
  // allowed only as thousands grouping (1,234,567) or lakh grouping (1,23,45,678).
  const PLAIN_NUMBER = /^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$/;
  const GROUPED_INT = /^(?:\d{1,3}(?:,\d{3})+|\d{1,2}(?:,\d{2})+,\d{3})$/;

  /**
   * Read a user-typed number. Returns { value } with the number (NaN for blank)
   * or { error: 'invalid' | 'comma' } when the text is not a plain decimal number.
   */
  function readNumber(value) {
    if (typeof value === 'number') return { value };
    if (value === null || value === undefined) return { value: NaN };
    const s = String(value).trim();
    if (s === '') return { value: NaN };
    let t = s;
    if (s.indexOf(',') !== -1) {
      const m = /^([+-]?)([\d,]*)((?:\.\d*)?(?:[eE][+-]?\d+)?)$/.exec(s);
      if (!m || !GROUPED_INT.test(m[2])) return { error: /^[+-]?[\d,.]+$/.test(s) ? 'comma' : 'invalid' };
      t = m[1] + m[2].replace(/,/g, '') + m[3];
    }
    if (!PLAIN_NUMBER.test(t)) return { error: 'invalid' };
    const n = Number(t);
    return Number.isFinite(n) ? { value: n } : { error: 'invalid' };
  }

  /** Parse a number from a user-supplied value. Accepts "1,234.5"; NaN when blank or unreadable. */
  function toNumber(value) {
    const r = readNumber(value);
    return r.error ? NaN : r.value;
  }

  function badNumber(value, label) {
    const r = readNumber(value);
    const name = label || 'this field';
    if (r.error === 'comma') fail(`Commas in ${name} may only group thousands, like 1,234,567 or 1,23,45,678. Use a point for decimals, like 1.5.`);
    fail(`Enter a valid number for ${name}.`);
  }

  function num(value, label, opts) {
    const o = opts || {};
    const n = toNumber(value);
    if (!Number.isFinite(n)) badNumber(value, label);
    if (o.min !== undefined && n < o.min) fail(`${sentence(label)} must be at least ${o.min}.`);
    if (o.max !== undefined && n > o.max) fail(`${sentence(label)} must be at most ${o.max}.`);
    if (o.positive && n <= 0) fail(`${sentence(label)} must be greater than 0.`);
    if (o.integer && !Number.isInteger(n)) fail(`${sentence(label)} must be a whole number.`);
    return n;
  }

  /**
   * Optional number: blank means "not given" and returns fallback; text that is
   * not a number is refused (naming label when given) instead of being ignored.
   */
  function optionalNum(value, fallback, label, opts) {
    if (value === null || value === undefined || (typeof value === 'number' && Number.isNaN(value))) return fallback;
    if (typeof value === 'string' && value.trim() === '') return fallback;
    return num(value, label, opts);
  }

  // ---- Safe lookups in option tables ----
  /** True only for the object's own keys, so "constructor" or "toString" never match. */
  function hasOwn(obj, key) { return obj !== null && obj !== undefined && Object.prototype.hasOwnProperty.call(obj, key); }

  /** obj[key] for an own key, otherwise fallback (undefined when not given). */
  function own(obj, key, fallback) { return hasOwn(obj, key) ? obj[key] : fallback; }

  /** obj[key] for an own key, otherwise a friendly "Choose ..." error naming label. */
  function choice(obj, key, label) {
    if (!hasOwn(obj, key)) fail(`Choose a valid ${label || 'option'}.`);
    return obj[key];
  }

  function round(n, decimals) {
    const d = decimals === undefined ? 2 : decimals;
    const f = Math.pow(10, d);
    return Math.round((n + Number.EPSILON) * f) / f;
  }

  /**
   * Format a number with thousands separators and exactly `decimals` places.
   * Never shows "-0.00". A value that rounds to zero shows as 0.00 (right for
   * money); pass keepTiny = true to show a tiny non-zero value like fmtSmart does.
   */
  function fmt(n, decimals, keepTiny) {
    const d = decimals === undefined ? 2 : decimals;
    if (!Number.isFinite(n)) return '—';
    const s = n.toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d });
    if (!/^-?[0.]*$/.test(s)) return s;
    return keepTiny && n !== 0 ? fmtSmart(n, d) : s.replace(/^-/, '');
  }

  /**
   * Like fmt, but with Indian (lakh/crore) grouping: the last three digits,
   * then groups of two. fmtLakh(125000) -> "1,25,000.00", fmtLakh(12345678.9, 1)
   * -> "1,23,45,678.9". Rounding, "—" for non-numbers and "never -0" follow fmt.
   */
  function fmtLakh(n, decimals, keepTiny) {
    const s = fmt(n, decimals, keepTiny);
    const m = /^(-?)([\d,]+)(\.\d*)?$/.exec(s);
    if (!m) return s; // "—", or a tiny value shown by fmtSmart
    const digits = m[2].replace(/,/g, '');
    const head = digits.slice(0, -3), tail = digits.slice(-3);
    const grouped = head ? head.replace(/\B(?=(\d{2})+$)/g, ',') + ',' + tail : tail;
    return m[1] + grouped + (m[3] || '');
  }

  const SUPERSCRIPT = { '-': '⁻', 0: '⁰', 1: '¹', 2: '²', 3: '³', 4: '⁴', 5: '⁵', 6: '⁶', 7: '⁷', 8: '⁸', 9: '⁹' };

  /**
   * Format a number dropping needless trailing zeros (max decimals). A non-zero
   * value too small for maxDecimals keeps 3 significant figures (0.000000123)
   * instead of collapsing to 0; below 1e-9 it is shown as 1.23 × 10⁻¹². Never "-0".
   */
  function fmtSmart(n, maxDecimals) {
    const d = maxDecimals === undefined ? 6 : maxDecimals;
    if (!Number.isFinite(n)) return '—';
    // Below 1e-12 a value is almost always floating-point noise (0.1 + 0.2 - 0.3), so it shows as 0.
    if (n === 0 || Math.abs(n) < 1e-12) return '0';
    const s = n.toLocaleString('en-US', { maximumFractionDigits: d });
    if (!/^-?[0.]*$/.test(s)) return s;
    const a = Math.abs(n);
    if (a < 1e-9) {
      const p = n.toExponential(2).split('e');
      return String(Number(p[0])) + ' × 10' + String(Number(p[1])).replace(/./g, c => SUPERSCRIPT[c]);
    }
    return n.toLocaleString('en-US', { maximumSignificantDigits: 3 });
  }

  function money(n, currency) {
    const c = currency === undefined ? '' : currency;
    return (c ? c + ' ' : '') + fmt(n, 2);
  }

  /** Percentage text; '—' (no % sign) when the value is not a number. */
  function pct(n, decimals) { return Number.isFinite(n) ? fmt(n, decimals === undefined ? 2 : decimals) + '%' : '—'; }

  function sum(arr) { return arr.reduce((a, b) => a + b, 0); }

  /** Standard loan payment (annuity). rate is per period as a fraction. */
  function pmt(rate, periods, principal) {
    if (periods <= 0) fail('Number of payments must be greater than 0.');
    if (rate === 0) return principal / periods;
    const f = Math.pow(1 + rate, periods);
    return (principal * rate * f) / (f - 1);
  }

  // ---- Dates (always UTC to avoid timezone/DST off-by-one bugs) ----
  const DAY_MS = 86400000;

  /**
   * Parse a YYYY-MM-DD date as UTC midnight. Years 0001 to 9999 are read as
   * written (Date.UTC alone would turn 0001-0099 into 1901-1999). Optional
   * opts.minYear / opts.maxYear refuse years outside a range with a clear message.
   */
  function parseDate(value, label, opts) {
    const o = opts || {};
    const s = String(value || '').trim();
    const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(s);
    if (!m) fail(`Enter a valid date for ${label || 'date'} (YYYY-MM-DD).`);
    const y = +m[1], mo = +m[2], d = +m[3];
    const minYear = o.minYear === undefined ? 1 : Math.max(1, o.minYear);
    const maxYear = o.maxYear === undefined ? 9999 : o.maxYear;
    if (y < minYear || y > maxYear) fail(`${sentence(label || 'Date')} must be between the years ${minYear} and ${maxYear}.`);
    const dt = utcDate(y, mo - 1, d);
    if (dt.getUTCFullYear() !== y || dt.getUTCMonth() !== mo - 1 || dt.getUTCDate() !== d) {
      fail(`${sentence(label || 'Date')} is not a real calendar date.`);
    }
    return dt;
  }

  function formatDate(dt) {
    const y = String(dt.getUTCFullYear()).padStart(4, '0');
    const m = String(dt.getUTCMonth() + 1).padStart(2, '0');
    const d = String(dt.getUTCDate()).padStart(2, '0');
    return `${y}-${m}-${d}`;
  }

  const WEEKDAYS = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];
  const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];

  function longDate(dt) {
    return `${WEEKDAYS[dt.getUTCDay()]}, ${dt.getUTCDate()} ${MONTHS[dt.getUTCMonth()]} ${dt.getUTCFullYear()}`;
  }

  function daysBetween(a, b) { return Math.round((b.getTime() - a.getTime()) / DAY_MS); }
  function addDays(dt, n) { return new Date(dt.getTime() + n * DAY_MS); }

  function isLeapYear(y) { return (y % 4 === 0 && y % 100 !== 0) || y % 400 === 0; }
  /** UTC midnight for year/month (0-based)/day; unlike Date.UTC, years 0-99 stay as given. */
  function utcDate(y, m0, d) { const dt = new Date(0); dt.setUTCFullYear(y, m0, d); return dt; }
  function daysInMonth(y, m0) { return utcDate(y, m0 + 1, 0).getUTCDate(); }

  /** Add calendar months, clamping the day (Jan 31 + 1 month = Feb 28/29). */
  function addMonths(dt, n) {
    const y = dt.getUTCFullYear();
    const m = dt.getUTCMonth() + n;
    const ty = y + Math.floor(m / 12);
    const tm = ((m % 12) + 12) % 12;
    const d = Math.min(dt.getUTCDate(), daysInMonth(ty, tm));
    return utcDate(ty, tm, d);
  }

  /**
   * Exact years/months/days from a to b (a <= b). Whole months are counted
   * with addMonths (clamping month ends), the rest are days, so the result is
   * never negative: Jan 31 -> Mar 1 is 1 month 1 day.
   */
  function ymdDiff(a, b) {
    if (b < a) fail('The end date must be after the start date.');
    let months = (b.getUTCFullYear() - a.getUTCFullYear()) * 12 + (b.getUTCMonth() - a.getUTCMonth());
    while (months > 0 && addMonths(a, months) > b) months--;
    const days = daysBetween(addMonths(a, months), b);
    return { years: Math.floor(months / 12), months: months % 12, days };
  }

  function todayISO() { return formatDate(new Date(Date.UTC(new Date().getFullYear(), new Date().getMonth(), new Date().getDate()))); }

  // ---- CSV ----
  function csvEscape(v) {
    const s = v === null || v === undefined ? '' : String(v);
    return /[",\n\r]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s;
  }

  /**
   * A cell made safe to open in a spreadsheet: text starting with = + - @ (or a
   * tab or carriage return) would run as a formula, so it gets a leading
   * apostrophe. Plain numbers such as "-5", "+3.5" or "-1,234.50" are kept as they are.
   */
  function csvSafeCell(v) {
    const s = v === null || v === undefined ? '' : String(v);
    if (!/^[=+\-@\t\r]/.test(s)) return s;
    const r = readNumber(s);
    return !r.error && s === s.trim() && Number.isFinite(r.value) ? s : "'" + s;
  }

  /** CSV text. opts.safe = true guards every cell against formula injection (csvSafeCell). */
  function toCSV(columns, rows, opts) {
    const cell = opts && opts.safe ? v => csvEscape(csvSafeCell(v)) : csvEscape;
    const lines = [columns.map(cell).join(',')];
    for (const r of rows) lines.push(r.map(cell).join(','));
    return lines.join('\n');
  }

  /** UTF-8 byte order mark: Excel needs it to read non-English text in a CSV file. */
  const CSV_BOM = '\uFEFF';

  /** Contents of a CSV file to download: BOM first, formula-safe cells. */
  function csvFile(columns, rows) { return CSV_BOM + toCSV(columns, rows, { safe: true }); }

  /** RFC 4180 CSV parser (quotes, escaped quotes, newlines in fields). */
  function parseCSV(text, delimiter) {
    const delim = delimiter || ',';
    const rows = [];
    let row = [], field = '', i = 0, inQuotes = false;
    const s = String(text).replace(/^﻿/, '');
    while (i < s.length) {
      const c = s[i];
      if (inQuotes) {
        if (c === '"') {
          if (s[i + 1] === '"') { field += '"'; i += 2; continue; }
          inQuotes = false; i++; continue;
        }
        field += c; i++; continue;
      }
      if (c === '"' && field === '') { inQuotes = true; i++; continue; }
      if (c === delim) { row.push(field); field = ''; i++; continue; }
      if (c === '\r') { i++; continue; }
      if (c === '\n') { row.push(field); rows.push(row); row = []; field = ''; i++; continue; }
      field += c; i++;
    }
    if (inQuotes) fail('The CSV has an unclosed quote.');
    if (field !== '' || row.length) { row.push(field); rows.push(row); }
    return rows;
  }

  function lines(text) { return String(text || '').split(/\r?\n/); }

  /** Seedable PRNG (mulberry32) so random tools are testable. */
  function rng(seed) {
    if (seed === undefined || seed === null) {
      if (typeof crypto !== 'undefined' && crypto.getRandomValues) {
        return function () { const a = new Uint32Array(1); crypto.getRandomValues(a); return a[0] / 4294967296; };
      }
      return Math.random;
    }
    let t = seed >>> 0;
    return function () {
      t += 0x6D2B79F5;
      let r = Math.imul(t ^ (t >>> 15), 1 | t);
      r ^= r + Math.imul(r ^ (r >>> 7), 61 | r);
      return ((r ^ (r >>> 14)) >>> 0) / 4294967296;
    };
  }

  const TWO32 = 4294967296, TWO53 = 9007199254740992;
  /**
   * A whole number from min to max inclusive, every value equally likely (no modulo bias).
   * rand() gives 32-bit steps, so ranges wider than 2^32 combine two draws (up to 2^53 values).
   */
  function randInt(rand, min, max) {
    const n = max - min + 1;
    if (!Number.isSafeInteger(min) || !Number.isSafeInteger(max) || n < 1 || n > TWO53) throw new RangeError('randInt range must be whole numbers within 2^53');
    if (n === 1) return min;
    if (n <= TWO32) {
      const limit = TWO32 - (TWO32 % n); // draws at or above this would favour low values
      for (;;) { const x = Math.floor(rand() * TWO32); if (x < limit) return min + Math.floor(x * n / limit); }
    }
    const limit = TWO53 - (TWO53 % n);
    for (;;) {
      const x = Math.floor(rand() * 2097152) * TWO32 + Math.floor(rand() * TWO32);
      if (x < limit) return min + (x % n);
    }
  }

  function shuffle(arr, rand) {
    const a = arr.slice();
    for (let i = a.length - 1; i > 0; i--) {
      const j = randInt(rand, 0, i);
      [a[i], a[j]] = [a[j], a[i]];
    }
    return a;
  }

  /**
   * Unit converter helper. `units` is a list of {id, label, factor} where factor
   * is the size of one unit in the base unit. Returns the value in every unit.
   */
  function convertUnits(units, value, fromId) {
    const from = units.find(u => u.id === fromId);
    if (!from) fail('Choose a unit to convert from.');
    const base = value * from.factor;
    return units.map(u => ({ id: u.id, label: u.label, value: base / u.factor }));
  }

  /** Spec + compute for a simple unit converter app. */
  function unitConverterSpec(units, opts) {
    const o = opts || {};
    return {
      inputs: [
        { id: 'value', label: 'Value', type: 'number', value: o.value || '1' },
        { id: 'from', label: 'From', type: 'select', value: o.from || units[0].id, options: units.map(u => ({ value: u.id, label: u.label })) }
      ],
      compute(v) {
        const x = num(v.value, 'Value', o.allowNegative ? {} : { min: 0 });
        const rows = convertUnits(units, x, v.from);
        const pick = rows.filter(r => r.id !== v.from);
        return {
          items: pick.slice(0, 4).map(r => ({ label: r.label, value: fmtSmart(r.value, Math.abs(r.value) < 1 ? 8 : 4) })),
          table: { caption: 'All units', columns: ['Unit', 'Value'], rows: rows.map(r => [r.label, fmtSmart(r.value, Math.abs(r.value) < 1 ? 10 : 6)]) },
          note: o.note || ''
        };
      }
    };
  }


  // ---- Images (plain RGBA objects; the runtime decodes files and encodes downloads) ----
  // An image is { width, height, data } with data a Uint8ClampedArray of width × height × 4
  // bytes: red, green, blue, alpha (0-255) for each pixel, row by row from the top left.
  const MAX_IMAGE_PIXELS = 40000000; // 40 megapixels: 160 MB of RGBA, about the most a phone browser can hold
  const IMAGE_FORMATS = { 'image/png': 'png', 'image/jpeg': 'jpg', 'image/webp': 'webp' };

  function checkSize(w, h, label) {
    const what = label || 'The image';
    if (!Number.isInteger(w) || !Number.isInteger(h) || w < 1 || h < 1) fail(`${sentence(what)} must be at least 1 × 1 pixels, in whole pixels.`);
    if (w * h > MAX_IMAGE_PIXELS) fail(`${sentence(what)} would be ${fmt(w, 0)} × ${fmt(h, 0)} pixels (${fmt(w * h / 1e6, 1)} megapixels). The limit is ${MAX_IMAGE_PIXELS / 1e6} megapixels.`);
  }

  /** A new image filled with one colour [r, g, b, a] (transparent black when not given). */
  function imageNew(w, h, rgba) {
    checkSize(w, h);
    const data = new Uint8ClampedArray(w * h * 4);
    const c = rgba || [0, 0, 0, 0];
    if (c[0] || c[1] || c[2] || c[3]) for (let i = 0; i < data.length; i += 4) { data[i] = c[0]; data[i + 1] = c[1]; data[i + 2] = c[2]; data[i + 3] = c[3] === undefined ? 255 : c[3]; }
    return { width: w, height: h, data };
  }

  /**
   * The image from an image input, or null when none is chosen yet. Anything
   * else that is not a whole, decoded RGBA image is refused with a friendly message.
   */
  function imageInput(v, label) {
    if (v === undefined || v === null || v === '') return null;
    const what = label || 'the image';
    if (typeof v !== 'object' || !v.data || typeof v.data.length !== 'number') fail(`Could not read ${what}. Choose the file again.`);
    checkSize(v.width, v.height, what);
    if (v.data.length !== v.width * v.height * 4) fail(`Could not read ${what}: its pixel data is incomplete. Choose the file again.`);
    return v;
  }

  /** [r, g, b, a] of the pixel at x, y (whole numbers inside the image). */
  function imagePixel(img, x, y) {
    if (!Number.isInteger(x) || !Number.isInteger(y) || x < 0 || y < 0 || x >= img.width || y >= img.height) fail(`The point ${x}, ${y} is outside the ${img.width} × ${img.height} image.`);
    const i = (y * img.width + x) * 4, d = img.data;
    return [d[i], d[i + 1], d[i + 2], d[i + 3]];
  }

  /** Sets the pixel at x, y to [r, g, b, a] (alpha 255 when not given). */
  function setPixel(img, x, y, rgba) {
    if (!Number.isInteger(x) || !Number.isInteger(y) || x < 0 || y < 0 || x >= img.width || y >= img.height) fail(`The point ${x}, ${y} is outside the ${img.width} × ${img.height} image.`);
    const i = (y * img.width + x) * 4, d = img.data;
    d[i] = rgba[0]; d[i + 1] = rgba[1]; d[i + 2] = rgba[2]; d[i + 3] = rgba[3] === undefined ? 255 : rgba[3];
  }

  /** A copy of the w × h rectangle whose top-left corner is x, y (all whole pixels, inside the image). */
  function imageCrop(img, x, y, w, h) {
    checkSize(w, h, 'The crop');
    if (!Number.isInteger(x) || !Number.isInteger(y) || x < 0 || y < 0 || x + w > img.width || y + h > img.height) {
      fail(`The crop ${w} × ${h} at ${x}, ${y} goes outside the ${img.width} × ${img.height} image.`);
    }
    const out = new Uint8ClampedArray(w * h * 4);
    for (let r = 0; r < h; r++) {
      const from = ((y + r) * img.width + x) * 4;
      out.set(img.data.subarray(from, from + w * 4), r * w * 4);
    }
    return { width: w, height: h, data: out };
  }

  /**
   * Weights for resampling n source pixels to m along one axis. Shrinking takes
   * the area average (each output pixel is the exact average of the source area
   * it covers); enlarging or keeping the size interpolates linearly between pixel centres.
   */
  function resampleWeights(n, m) {
    const start = new Int32Array(m + 1), idx = [], wt = [];
    if (m < n) {
      const scale = n / m;
      for (let i = 0; i < m; i++) {
        start[i] = idx.length;
        const a = i * scale, b = (i + 1) * scale;
        for (let k = Math.floor(a); k < Math.min(n, Math.ceil(b)); k++) {
          const cover = Math.min(b, k + 1) - Math.max(a, k);
          if (cover > 1e-12) { idx.push(k); wt.push(cover / scale); }
        }
      }
    } else {
      for (let i = 0; i < m; i++) {
        start[i] = idx.length;
        const pos = Math.min(n - 1, Math.max(0, (i + 0.5) * n / m - 0.5));
        const k = Math.floor(pos), t = pos - k;
        idx.push(k); wt.push(1 - t);
        if (t > 1e-12 && k + 1 < n) { idx.push(k + 1); wt.push(t); }
      }
    }
    start[m] = idx.length;
    return { start, idx: Int32Array.from(idx), w: Float64Array.from(wt) };
  }

  /**
   * Resized copy of img at w × h. Area average when shrinking, bilinear when
   * enlarging, each axis on its own. Colours are weighted by alpha (premultiplied)
   * so transparent pixels never darken or tint their neighbours.
   */
  function imageResize(img, w, h) {
    checkSize(w, h, 'The new size');
    const sw = img.width, sh = img.height, src = img.data;
    const out = new Uint8ClampedArray(w * h * 4);
    const W = resampleWeights(sw, w), H = resampleWeights(sh, h);
    const across = w * sh <= sw * h; // do first the pass with the smaller in-between image
    const midW = across ? w : sw, midH = across ? sh : h;
    const mid = new Float32Array(midW * midH * 4);
    // Pass 1 reads the source (premultiplying), pass 2 reads mid and un-premultiplies.
    const first = across ? W : H;
    for (let line = 0; line < (across ? sh : sw); line++) {
      for (let i = 0; i < (across ? w : h); i++) {
        let r = 0, g = 0, b = 0, a = 0;
        for (let k = first.start[i]; k < first.start[i + 1]; k++) {
          const p = (across ? line * sw + first.idx[k] : first.idx[k] * sw + line) * 4, f = first.w[k], al = src[p + 3] * f;
          r += src[p] * al; g += src[p + 1] * al; b += src[p + 2] * al; a += al;
        }
        const q = (across ? line * midW + i : i * midW + line) * 4;
        mid[q] = r / 255; mid[q + 1] = g / 255; mid[q + 2] = b / 255; mid[q + 3] = a;
      }
    }
    const second = across ? H : W;
    for (let line = 0; line < (across ? w : h); line++) {
      for (let i = 0; i < (across ? h : w); i++) {
        let r = 0, g = 0, b = 0, a = 0;
        for (let k = second.start[i]; k < second.start[i + 1]; k++) {
          const p = (across ? second.idx[k] * midW + line : line * midW + second.idx[k]) * 4, f = second.w[k];
          r += mid[p] * f; g += mid[p + 1] * f; b += mid[p + 2] * f; a += mid[p + 3] * f;
        }
        const q = (across ? i * w + line : line * w + i) * 4;
        if (a > 1e-6) { const u = 255 / a; out[q] = Math.round(r * u); out[q + 1] = Math.round(g * u); out[q + 2] = Math.round(b * u); out[q + 3] = Math.round(a); }
      }
    }
    return { width: w, height: h, data: out };
  }

  /** Paints [r, g, b, a] over one pixel ("source over" blending, as a canvas does). */
  function blendPixel(d, i, c) {
    const sa = (c[3] === undefined ? 255 : c[3]) / 255;
    if (sa <= 0) return;
    const da = d[i + 3] / 255, oa = sa + da * (1 - sa);
    for (let k = 0; k < 3; k++) d[i + k] = Math.round((c[k] * sa + d[i + k] * da * (1 - sa)) / oa);
    d[i + 3] = Math.round(oa * 255);
  }

  /** Paints a rectangle of [r, g, b, a] over the image, clipped to its edges. */
  function imageFillRect(img, x, y, w, h, rgba) {
    const x0 = Math.max(0, Math.round(x)), y0 = Math.max(0, Math.round(y));
    const x1 = Math.min(img.width, Math.round(x + w)), y1 = Math.min(img.height, Math.round(y + h));
    for (let yy = y0; yy < y1; yy++) for (let xx = x0; xx < x1; xx++) blendPixel(img.data, (yy * img.width + xx) * 4, rgba);
    return img;
  }

  /** Draws `top` onto `img` with its top-left corner at whole pixels x, y, blending its transparency. */
  function imageDraw(img, top, x, y) {
    const x0 = Math.max(0, x), y0 = Math.max(0, y), x1 = Math.min(img.width, x + top.width), y1 = Math.min(img.height, y + top.height);
    const t = top.data, c = [0, 0, 0, 0];
    for (let yy = y0; yy < y1; yy++) for (let xx = x0; xx < x1; xx++) {
      const j = ((yy - y) * top.width + (xx - x)) * 4;
      c[0] = t[j]; c[1] = t[j + 1]; c[2] = t[j + 2]; c[3] = t[j + 3];
      blendPixel(img.data, (yy * img.width + xx) * 4, c);
    }
    return img;
  }

  /** Reads "#rgb" or "#rrggbb" into [r, g, b]; anything else is refused naming label. */
  function parseHexColor(value, label) {
    const s = String(value === undefined || value === null ? '' : value).trim();
    const m = /^#?([0-9a-f]{3}|[0-9a-f]{6})$/i.exec(s);
    if (!m) fail(`Enter ${label || 'the colour'} as a hex code like #1e90ff.`);
    const h = m[1].length === 3 ? m[1].replace(/./g, c => c + c) : m[1];
    return [parseInt(h.slice(0, 2), 16), parseInt(h.slice(2, 4), 16), parseInt(h.slice(4, 6), 16)];
  }

  /** "#rrggbb" in lower case for [r, g, b]. */
  function toHex(rgb) { return '#' + rgb.slice(0, 3).map(c => Math.max(0, Math.min(255, Math.round(c))).toString(16).padStart(2, '0')).join(''); }

  /**
   * The largest w × h of the given aspect ratio (rw : rh) that fits inside
   * maxW × maxH, in whole pixels and at least 1 × 1.
   */
  function fitRatio(maxW, maxH, rw, rh) {
    if (maxW * rh <= maxH * rw) return { width: maxW, height: Math.max(1, Math.min(maxH, Math.round(maxW * rh / rw))) };
    return { width: Math.max(1, Math.min(maxW, Math.round(maxH * rw / rh))), height: maxH };
  }

  /**
   * The crop box of aspect ratio rw : rh inside an sw × sh image: the largest one,
   * made smaller by zoom (1 = largest, 2 = half as wide), placed by focus fx, fy
   * (0 = left/top edge, 0.5 = centre, 1 = right/bottom edge). Whole pixels.
   */
  function coverCrop(sw, sh, rw, rh, fx, fy, zoom) {
    const box = fitRatio(sw, sh, rw, rh), z = zoom === undefined ? 1 : zoom;
    const w = Math.max(1, Math.min(sw, Math.round(box.width / z))), h = Math.max(1, Math.min(sh, Math.round(box.height / z)));
    const ax = fx === undefined ? 0.5 : Math.max(0, Math.min(1, fx)), ay = fy === undefined ? 0.5 : Math.max(0, Math.min(1, fy));
    return { x: Math.round((sw - w) * ax), y: Math.round((sh - h) * ay), width: w, height: h };
  }

  /** A copy of img laid over an opaque [r, g, b] background (what a JPEG needs: it has no transparency). */
  function imageFlatten(img, rgb) {
    const d = img.data, out = new Uint8ClampedArray(d.length);
    for (let i = 0; i < d.length; i += 4) {
      const a = d[i + 3] / 255;
      out[i] = Math.round(d[i] * a + rgb[0] * (1 - a)); out[i + 1] = Math.round(d[i + 1] * a + rgb[1] * (1 - a)); out[i + 2] = Math.round(d[i + 2] * a + rgb[2] * (1 - a)); out[i + 3] = 255;
    }
    return { width: img.width, height: img.height, data: out };
  }

  /** How many pixels are not fully opaque (alpha below 255). */
  function imageSeeThrough(img) {
    let n = 0;
    for (let i = 3; i < img.data.length; i += 4) if (img.data[i] < 255) n++;
    return n;
  }

  /** A friendly file size: 812 bytes, 14.2 KB, 3.40 MB. */
  function fileSize(n) { return n < 1024 ? `${fmt(n, 0)} bytes` : n < 1048576 ? `${fmt(n / 1024, 1)} KB` : `${fmt(n / 1048576, 2)} MB`; }

  /** A safe download name: letters, digits, dot, dash and underscore only, with the right extension. */
  function imageFilename(base, format) {
    const ext = IMAGE_FORMATS[format] || 'png';
    const stem = String(base || 'image').replace(/\.[A-Za-z0-9]{1,5}$/, '').replace(/[^A-Za-z0-9._-]+/g, '-').replace(/^[-.]+|[-.]+$/g, '').slice(0, 80) || 'image';
    return stem + '.' + ext;
  }

  /**
   * An .ico file holding PNG images (allowed since Windows Vista, read by every
   * current browser): a 6-byte header, a 16-byte entry per image, then the PNGs.
   * list: [{ width, height, bytes: Uint8Array of a PNG }], each side 1 to 256.
   */
  function icoFromPngs(list) {
    if (!list.length) fail('An icon file needs at least one image.');
    const head = 6 + 16 * list.length;
    const total = list.reduce((s, x) => s + x.bytes.length, head);
    const out = new Uint8Array(total), dv = new DataView(out.buffer);
    dv.setUint16(0, 0, true); dv.setUint16(2, 1, true); dv.setUint16(4, list.length, true);
    let at = head;
    list.forEach((x, i) => {
      if (x.width < 1 || x.width > 256 || x.height < 1 || x.height > 256) fail('Icon images must be 1 to 256 pixels on each side.');
      const e = 6 + 16 * i;
      out[e] = x.width === 256 ? 0 : x.width; out[e + 1] = x.height === 256 ? 0 : x.height; // 0 means 256
      out[e + 2] = 0; out[e + 3] = 0;                     // no palette, reserved
      dv.setUint16(e + 4, 1, true); dv.setUint16(e + 6, 32, true); // colour planes, bits per pixel
      dv.setUint32(e + 8, x.bytes.length, true); dv.setUint32(e + 12, at, true);
      out.set(x.bytes, at); at += x.bytes.length;
    });
    return out;
  }

  // ---- Drawings (the value of a type: 'draw' input) ----
  // Freehand: { width, height, strokes: [{ color: '#rrggbb', size, erase, points: [[x, y], ...] }] }
  // in canvas pixels (x right, y down, 0, 0 at the top-left corner of the pad).
  // Grid (pixel art): { cols, rows, cells: ['' (empty) or '#rrggbb', ...] } row by row from the top left.
  const DRAW_MAX_SIDE = 4000, DRAW_MAX_STROKES = 5000, DRAW_MAX_POINTS = 200000, DRAW_MAX_PEN = 400, GRID_MAX = 128;
  const HEX6 = /^#[0-9a-f]{6}$/i;

  /**
   * The drawing from a draw input, checked and copied, or null when there is none yet.
   * Anything that is not a drawing this runtime makes is refused with a friendly message.
   */
  function drawingInput(v, label) {
    if (v === undefined || v === null || v === '') return null;
    const bad = () => fail(`Could not read ${label || 'the drawing'}. Press Clear and draw it again.`);
    if (typeof v !== 'object') bad();
    const whole = (n, max) => Number.isInteger(n) && n >= 1 && n <= max;
    if (v.cells !== undefined) {
      if (!whole(v.cols, GRID_MAX) || !whole(v.rows, GRID_MAX) || !Array.isArray(v.cells) || v.cells.length !== v.cols * v.rows) bad();
      const cells = v.cells.map(c => { if (c === '' || c === null || c === undefined) return ''; if (typeof c !== 'string' || !HEX6.test(c)) bad(); return c.toLowerCase(); });
      return { grid: true, cols: v.cols, rows: v.rows, width: v.cols, height: v.rows, cells };
    }
    if (!whole(v.width, DRAW_MAX_SIDE) || !whole(v.height, DRAW_MAX_SIDE)) bad();
    const list = v.strokes === undefined ? [] : v.strokes;
    if (!Array.isArray(list)) bad();
    if (list.length > DRAW_MAX_STROKES) fail(`${sentence(label || 'the drawing')} has ${fmt(list.length, 0)} strokes. The limit is ${fmt(DRAW_MAX_STROKES, 0)}: press Clear and draw it again.`);
    const far = 10 * Math.max(v.width, v.height);
    let total = 0;
    const strokes = list.map(st => {
      if (!st || typeof st !== 'object' || typeof st.color !== 'string' || !HEX6.test(st.color) || !Array.isArray(st.points) || !st.points.length) bad();
      if (typeof st.size !== 'number' || !Number.isFinite(st.size) || st.size < 0.5 || st.size > DRAW_MAX_PEN) bad();
      total += st.points.length;
      if (total > DRAW_MAX_POINTS) fail(`${sentence(label || 'the drawing')} is too detailed (over ${fmt(DRAW_MAX_POINTS, 0)} points). Press Clear and draw it again.`);
      const points = st.points.map(p => {
        if (!Array.isArray(p) || p.length < 2 || typeof p[0] !== 'number' || typeof p[1] !== 'number' || !Number.isFinite(p[0]) || !Number.isFinite(p[1]) || Math.abs(p[0]) > far || Math.abs(p[1]) > far) bad();
        return [p[0], p[1]];
      });
      return { color: st.color.toLowerCase(), size: st.size, erase: !!st.erase, points };
    });
    return { grid: false, width: v.width, height: v.height, strokes };
  }

  /**
   * Paints strokes onto img as a canvas does with round caps and joins: every pixel
   * whose centre is within size / 2 of the stroke's path is covered, with a one-pixel
   * soft edge (coverage = size / 2 + 0.5 - distance, clamped to 0..1). Overlaps
   * within one stroke never darken it. An erase stroke removes paint (alpha) instead.
   * opts: scale (default 1) and dx, dy, so a point x, y lands at x × scale + dx, y × scale + dy.
   */
  function drawStrokes(img, strokes, opts) {
    const o = opts || {}, s = o.scale === undefined ? 1 : o.scale, ox = o.dx || 0, oy = o.dy || 0;
    const W = img.width, H = img.height, d = img.data;
    for (const st of strokes) {
      const r = st.size * s / 2, pts = st.points.map(p => [p[0] * s + ox, p[1] * s + oy]);
      let mx0 = Infinity, my0 = Infinity, mx1 = -Infinity, my1 = -Infinity;
      for (const p of pts) { mx0 = Math.min(mx0, p[0]); my0 = Math.min(my0, p[1]); mx1 = Math.max(mx1, p[0]); my1 = Math.max(my1, p[1]); }
      const bx0 = Math.max(0, Math.floor(mx0 - r - 1)), by0 = Math.max(0, Math.floor(my0 - r - 1));
      const bx1 = Math.min(W, Math.ceil(mx1 + r + 1)), by1 = Math.min(H, Math.ceil(my1 + r + 1));
      if (bx0 >= bx1 || by0 >= by1) continue;
      const bw = bx1 - bx0, cov = new Float32Array(bw * (by1 - by0));
      for (let i = 0; i < pts.length; i++) {
        const a = pts[i], b = pts[Math.min(i + 1, pts.length - 1)];
        if (i > 0 && i === pts.length - 1) break; // the last point is the end of the previous segment
        const vx = b[0] - a[0], vy = b[1] - a[1], len2 = vx * vx + vy * vy;
        const x0 = Math.max(bx0, Math.floor(Math.min(a[0], b[0]) - r - 1)), x1 = Math.min(bx1, Math.ceil(Math.max(a[0], b[0]) + r + 1));
        const y0 = Math.max(by0, Math.floor(Math.min(a[1], b[1]) - r - 1)), y1 = Math.min(by1, Math.ceil(Math.max(a[1], b[1]) + r + 1));
        for (let y = y0; y < y1; y++) for (let x = x0; x < x1; x++) {
          const px = x + 0.5 - a[0], py = y + 0.5 - a[1];
          const t = len2 > 0 ? Math.max(0, Math.min(1, (px * vx + py * vy) / len2)) : 0;
          const ex = px - t * vx, ey = py - t * vy;
          const c = Math.min(1, r + 0.5 - Math.sqrt(ex * ex + ey * ey));
          const k = (y - by0) * bw + (x - bx0);
          if (c > cov[k]) cov[k] = c;
        }
      }
      const rgb = parseHexColor(st.color), col = [rgb[0], rgb[1], rgb[2], 0];
      for (let y = by0; y < by1; y++) for (let x = bx0; x < bx1; x++) {
        const c = cov[(y - by0) * bw + (x - bx0)];
        if (c <= 0) continue;
        const i = (y * W + x) * 4;
        if (st.erase) d[i + 3] = Math.round(d[i + 3] * (1 - c));
        else { col[3] = c * 255; blendPixel(d, i, col); }
      }
    }
    return img;
  }

  /** A new width × height image with the strokes painted on it: transparent, or over opts.background [r, g, b]. */
  function rasterStrokes(width, height, strokes, opts) {
    const img = drawStrokes(imageNew(width, height), strokes, opts);
    return opts && opts.background ? imageFlatten(img, opts.background) : img;
  }

  /** The box the ink of the strokes covers (erase strokes left out), pen width included, or null when there is none. */
  function strokeBounds(strokes) {
    let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
    for (const st of strokes) {
      if (st.erase) continue;
      const r = st.size / 2;
      for (const p of st.points) { x0 = Math.min(x0, p[0] - r); y0 = Math.min(y0, p[1] - r); x1 = Math.max(x1, p[0] + r); y1 = Math.max(y1, p[1] + r); }
    }
    return x0 === Infinity ? null : { x0, y0, x1, y1, width: x1 - x0, height: y1 - y0 };
  }

  /**
   * Scale and offset that draw the ink box `b` (from strokeBounds) into an image
   * `width` pixels wide with `pad` pixels of margin on every side; the height follows the shape.
   * Returns { scale, dx, dy, width, height } for drawStrokes / rasterStrokes.
   */
  function fitStrokes(b, width, pad) {
    const p = pad || 0, inner = width - 2 * p;
    if (inner < 1) fail(`The width must be more than twice the margin (${fmt(2 * p, 0)} pixels).`);
    const scale = inner / Math.max(b.width, 1e-9);
    const height = Math.max(1, Math.round(b.height * scale)) + 2 * p;
    checkSize(width, height, 'The image');
    return { scale, dx: p - b.x0 * scale, dy: p + (height - 2 * p - b.height * scale) / 2 - b.y0 * scale, width, height };
  }

  /** The smallest box holding every pixel that is not fully transparent, or null when the image is empty. */
  function inkBounds(img) {
    const W = img.width, d = img.data;
    let x0 = W, y0 = img.height, x1 = -1, y1 = -1;
    for (let y = 0; y < img.height; y++) for (let x = 0; x < W; x++) {
      if (d[(y * W + x) * 4 + 3] === 0) continue;
      if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y;
    }
    return x1 < 0 ? null : { x: x0, y: y0, width: x1 - x0 + 1, height: y1 - y0 + 1 };
  }

  /** img cut down to its ink (inkBounds) with `pad` transparent pixels around it; null when there is no ink. */
  function imageTrim(img, pad) {
    const b = inkBounds(img), p = pad || 0;
    if (!b) return null;
    if (!Number.isInteger(p) || p < 0) fail('The margin must be a whole number of pixels, 0 or more.');
    const out = imageNew(b.width + 2 * p, b.height + 2 * p);
    return imageDraw(out, imageCrop(img, b.x, b.y, b.width, b.height), p, p);
  }

  /** img enlarged k times with nearest-neighbour sampling: every pixel becomes a k × k block, edges stay sharp. */
  function scaleNearest(img, k) {
    if (!Number.isInteger(k) || k < 1) fail('The scale must be a whole number, 1 or more.');
    const W = img.width * k, H = img.height * k;
    checkSize(W, H, 'The enlarged image');
    const out = new Uint8ClampedArray(W * H * 4), d = img.data;
    for (let y = 0; y < H; y++) {
      const sy = Math.floor(y / k);
      for (let x = 0; x < W; x++) {
        const i = (sy * img.width + Math.floor(x / k)) * 4, j = (y * W + x) * 4;
        out[j] = d[i]; out[j + 1] = d[i + 1]; out[j + 2] = d[i + 2]; out[j + 3] = d[i + 3];
      }
    }
    return { width: W, height: H, data: out };
  }

  /** One pixel per cell of a grid drawing: its colour, or transparent for an empty cell. */
  function cellsImage(cols, rows, cells) {
    const img = imageNew(cols, rows);
    cells.forEach((c, i) => { if (c) { const rgb = parseHexColor(c); img.data.set([rgb[0], rgb[1], rgb[2], 255], i * 4); } });
    return img;
  }

  return {
    convertUnits, unitConverterSpec,
    InputError, fail, toNumber, readNumber, num, optionalNum, hasOwn, own, choice, sentence, round, fmt, fmtLakh, fmtSmart, money, pct, sum, pmt,
    parseDate, formatDate, longDate, daysBetween, addDays, addMonths, ymdDiff, isLeapYear, daysInMonth, utcDate, todayISO,
    WEEKDAYS, MONTHS, csvEscape, csvSafeCell, toCSV, csvFile, CSV_BOM, parseCSV, lines, rng, randInt, shuffle, DAY_MS,
    MAX_IMAGE_PIXELS, IMAGE_FORMATS, imageNew, imageInput, imagePixel, setPixel, imageCrop, imageResize, resampleWeights, blendPixel, imageFillRect, imageDraw,
    parseHexColor, toHex, fitRatio, coverCrop, imageFlatten, imageSeeThrough, fileSize, imageFilename, icoFromPngs,
    drawingInput, drawStrokes, rasterStrokes, strokeBounds, fitStrokes, inkBounds, imageTrim, scaleNearest, cellsImage, DRAW_MAX_SIDE, GRID_MAX
  };
});
