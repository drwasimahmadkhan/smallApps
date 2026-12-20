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

  /** Parse a number from a user-supplied value. Accepts "1,234.5". */
  function toNumber(value) {
    if (typeof value === 'number') return value;
    if (value === null || value === undefined) return NaN;
    const s = String(value).trim().replace(/,/g, '');
    if (s === '') return NaN;
    return Number(s);
  }

  function num(value, label, opts) {
    const o = opts || {};
    const n = toNumber(value);
    if (!Number.isFinite(n)) fail(`Enter a valid number for ${label}.`);
    if (o.min !== undefined && n < o.min) fail(`${label} must be at least ${o.min}.`);
    if (o.max !== undefined && n > o.max) fail(`${label} must be at most ${o.max}.`);
    if (o.positive && n <= 0) fail(`${label} must be greater than 0.`);
    if (o.integer && !Number.isInteger(n)) fail(`${label} must be a whole number.`);
    return n;
  }

  function optionalNum(value, fallback) {
    const n = toNumber(value);
    return Number.isFinite(n) ? n : fallback;
  }

  function round(n, decimals) {
    const d = decimals === undefined ? 2 : decimals;
    const f = Math.pow(10, d);
    return Math.round((n + Number.EPSILON) * f) / f;
  }

  /** Format a number with thousands separators. */
  function fmt(n, decimals) {
    const d = decimals === undefined ? 2 : decimals;
    if (!Number.isFinite(n)) return '—';
    return n.toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d });
  }

  /** Format a number dropping needless trailing zeros (max decimals). */
  function fmtSmart(n, maxDecimals) {
    const d = maxDecimals === undefined ? 6 : maxDecimals;
    if (!Number.isFinite(n)) return '—';
    return n.toLocaleString('en-US', { maximumFractionDigits: d });
  }

  function money(n, currency) {
    const c = currency === undefined ? '' : currency;
    return (c ? c + ' ' : '') + fmt(n, 2);
  }

  function pct(n, decimals) { return fmt(n, decimals === undefined ? 2 : decimals) + '%'; }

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

  function parseDate(value, label) {
    const s = String(value || '').trim();
    const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(s);
    if (!m) fail(`Enter a valid date for ${label || 'date'} (YYYY-MM-DD).`);
    const y = +m[1], mo = +m[2], d = +m[3];
    const t = Date.UTC(y, mo - 1, d);
    const dt = new Date(t);
    if (dt.getUTCFullYear() !== y || dt.getUTCMonth() !== mo - 1 || dt.getUTCDate() !== d) {
      fail(`${label || 'Date'} is not a real calendar date.`);
    }
    return dt;
  }

  function formatDate(dt) {
    const y = dt.getUTCFullYear();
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
  function daysInMonth(y, m0) { return new Date(Date.UTC(y, m0 + 1, 0)).getUTCDate(); }

  /** Add calendar months, clamping the day (Jan 31 + 1 month = Feb 28/29). */
  function addMonths(dt, n) {
    const y = dt.getUTCFullYear();
    const m = dt.getUTCMonth() + n;
    const ty = y + Math.floor(m / 12);
    const tm = ((m % 12) + 12) % 12;
    const d = Math.min(dt.getUTCDate(), daysInMonth(ty, tm));
    return new Date(Date.UTC(ty, tm, d));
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
    let s = v === null || v === undefined ? '' : String(v);
    if (/^[=+\-@]/.test(s)) s = "'" + s;
    return /[",\n\r]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s;
  }

  function toCSV(columns, rows) {
    const lines = [columns.map(csvEscape).join(',')];
    for (const r of rows) lines.push(r.map(csvEscape).join(','));
    return lines.join('\n');
  }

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

  function randInt(rand, min, max) { return min + Math.floor(rand() * (max - min + 1)); }

  function shuffle(arr, rand) {
    const a = arr.slice();
    for (let i = a.length - 1; i > 0; i--) {
      const j = Math.floor(rand() * (i + 1));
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

  return {
    convertUnits, unitConverterSpec,
    InputError, fail, toNumber, num, optionalNum, round, fmt, fmtSmart, money, pct, sum, pmt,
    parseDate, formatDate, longDate, daysBetween, addDays, addMonths, ymdDiff, isLeapYear, daysInMonth, todayISO,
    WEEKDAYS, MONTHS, csvEscape, toCSV, parseCSV, lines, rng, randInt, shuffle, DAY_MS
  };
});
