(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'json-schema-validator', name: 'JSON Schema Validator', tagline: 'Check JSON against a simple schema',
    features: ['Common JSON Schema keywords: type, required, properties, items, enum, const, min/max, length, pattern', 'allOf, anyOf, oneOf, not, if/then/else and local $ref (#/definitions, #/$defs)', 'Formats: date, date-time, time, email, uri, uuid, ipv4', 'Every problem listed with the path to the value', 'Lists any keyword it does not check, so nothing is silently skipped']
  };

  const ANNOTATIONS = new Set(['$schema', '$id', 'id', '$comment', 'title', 'description', 'default', 'examples', 'readOnly', 'writeOnly', 'deprecated', 'definitions', '$defs', 'contentMediaType', 'contentEncoding']);
  const HANDLED = new Set(['type', 'enum', 'const', 'minimum', 'maximum', 'exclusiveMinimum', 'exclusiveMaximum', 'multipleOf', 'minLength', 'maxLength', 'pattern', 'format',
    'items', 'prefixItems', 'additionalItems', 'minItems', 'maxItems', 'uniqueItems', 'contains', 'properties', 'required', 'additionalProperties', 'patternProperties',
    'minProperties', 'maxProperties', 'allOf', 'anyOf', 'oneOf', 'not', 'if', 'then', 'else', '$ref']);
  const TYPES = ['null', 'boolean', 'object', 'array', 'number', 'integer', 'string'];
  const MAX_ERRORS = 500;

  /** Parse JSON with a message that says where the mistake is. */
  function parseJSON(text, label) {
    const s = String(text === undefined || text === null ? '' : text);
    if (!s.trim()) L.fail(`Paste the ${label} first.`);
    if (s.length > 5000000) L.fail(`The ${label} is too long (over 5 MB).`);
    try { return JSON.parse(s); } catch (e) {
      const at = errorAt(s);
      const before = s.slice(0, at).split('\n');
      const what = at >= s.length ? 'the text ends too early' : `unexpected ${JSON.stringify(s[at])}`;
      L.fail(`The ${label} is not valid JSON at line ${before.length}, column ${before[before.length - 1].length + 1} (${what}). Check for a missing comma, quote or bracket.`);
    }
  }

  /** Index of the first character where `s` stops being valid JSON (browsers word this differently, so find it ourselves). */
  function errorAt(s) {
    let i = 0;
    const ws = () => { while (i < s.length && ' \t\n\r'.includes(s[i])) i++; };
    const bad = () => { throw i; };
    function str() {
      i++;
      while (i < s.length) {
        const c = s[i];
        if (c === '"') { i++; return; }
        if (c === '\\') {
          const n = s[i + 1];
          if (n === 'u') { if (!/^[0-9a-fA-F]{4}$/.test(s.slice(i + 2, i + 6))) { i += 2; bad(); } i += 6; continue; }
          if (n === undefined || !'"\\/bfnrt'.includes(n)) { i++; bad(); }
          i += 2; continue;
        }
        if (c < ' ') bad();
        i++;
      }
      bad();
    }
    function val(depth) {
      if (depth > 5000) bad();
      ws();
      const c = s[i];
      if (c === '{') {
        i++; ws();
        if (s[i] === '}') { i++; return; }
        for (;;) { ws(); if (s[i] !== '"') bad(); str(); ws(); if (s[i] !== ':') bad(); i++; val(depth + 1); ws(); if (s[i] === ',') { i++; continue; } if (s[i] === '}') { i++; return; } bad(); }
      }
      if (c === '[') {
        i++; ws();
        if (s[i] === ']') { i++; return; }
        for (;;) { val(depth + 1); ws(); if (s[i] === ',') { i++; continue; } if (s[i] === ']') { i++; return; } bad(); }
      }
      if (c === '"') return str();
      const m = /^-?(0|[1-9]\d*)(\.\d+)?([eE][-+]?\d+)?/.exec(s.slice(i, i + 400));
      if (m && m[0] !== '-') { i += m[0].length; return; }
      for (const w of ['true', 'false', 'null']) if (s.startsWith(w, i)) { i += w.length; return; }
      bad();
    }
    try { val(0); ws(); return i < s.length ? i : s.length; } catch (pos) { return typeof pos === 'number' ? pos : 0; }
  }

  function typeOf(x) {
    if (x === null) return 'null';
    if (Array.isArray(x)) return 'array';
    if (typeof x === 'number') return Number.isInteger(x) ? 'integer' : 'number';
    return typeof x;
  }
  function isType(t, x) {
    const k = typeOf(x);
    return t === k || (t === 'number' && k === 'integer');
  }
  /** Stable text form for equality: object keys sorted. */
  function canon(x) {
    if (Array.isArray(x)) return '[' + x.map(canon).join(',') + ']';
    if (x && typeof x === 'object') return '{' + Object.keys(x).sort().map(k => JSON.stringify(k) + ':' + canon(x[k])).join(',') + '}';
    return JSON.stringify(x);
  }
  function show(x) { const s = JSON.stringify(x); return s.length > 60 ? s.slice(0, 57) + '...' : s; }
  function ptr(path, key) { return path + '/' + String(key).replace(/~/g, '~0').replace(/\//g, '~1'); }

  function realDate(y, m, d) { const t = new Date(Date.UTC(y, m - 1, d)); return t.getUTCFullYear() === y && t.getUTCMonth() === m - 1 && t.getUTCDate() === d; }
  const FORMATS = {
    date: s => { const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(s); return !!m && realDate(+m[1], +m[2], +m[3]); },
    time: s => { const m = /^(\d{2}):(\d{2}):(\d{2})(\.\d+)?([Zz]|[+-](\d{2}):(\d{2}))$/.exec(s); return !!m && +m[1] < 24 && +m[2] < 60 && +m[3] <= 60 && (!m[6] || (+m[6] < 24 && +m[7] < 60)); },
    'date-time': s => { const k = s.search(/[Tt]/); return k === 10 && FORMATS.date(s.slice(0, 10)) && FORMATS.time(s.slice(11)); },
    email: s => /^[^\s@"(),:;<>[\]\\]+@[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?)+$/.test(s),
    uri: s => /^[A-Za-z][A-Za-z0-9+.-]*:[^\s]*$/.test(s),
    uuid: s => /^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$/.test(s),
    ipv4: s => /^(25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)(\.(25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)){3}$/.test(s)
  };

  /**
   * Validate `data` against `schema`. Returns { errors: [{path, message}], ignored: [keyword...] }.
   * A broken schema (unknown type, bad regex, missing $ref) is refused with a friendly message.
   */
  function validate(schema, data, opts) {
    const o = opts || {};
    const ignored = new Set();
    const regexCache = new Map();
    let steps = 0;

    function resolve(ref, spath) {
      if (typeof ref !== 'string' || !ref.startsWith('#')) L.fail(`${spath}: only local references such as "#/definitions/name" are supported (got ${show(ref)}).`);
      let node = schema;
      const parts = ref.slice(1).split('/').slice(1).map(p => decodeURIComponent(p).replace(/~1/g, '/').replace(/~0/g, '~'));
      for (const p of parts) {
        if (node === null || typeof node !== 'object' || !(p in node)) L.fail(`${spath}: the reference "${ref}" points to nothing in the schema.`);
        node = node[p];
      }
      return node;
    }
    function regex(p, spath) {
      if (!regexCache.has(p)) {
        try { regexCache.set(p, new RegExp(p, 'u')); } catch (e) { L.fail(`${spath}: "${p}" is not a valid regular expression.`); }
      }
      return regexCache.get(p);
    }
    function numberKw(s, k, spath) { if (typeof s[k] !== 'number') L.fail(`${spath}/${k} must be a number.`); return s[k]; }
    function countKw(s, k, spath) { if (!Number.isInteger(s[k]) || s[k] < 0) L.fail(`${spath}/${k} must be a whole number of 0 or more.`); return s[k]; }
    function schemaList(s, k, spath) { if (!Array.isArray(s[k]) || !s[k].length) L.fail(`${spath}/${k} must be a non-empty list of schemas.`); return s[k]; }

    function check(s, x, path, spath, errs, depth) {
      if (++steps > 2000000) L.fail('The check is too large to finish here (over 2 million steps).');
      if (depth > 300) L.fail('The schema or the data is nested too deeply (or a $ref points back to itself).');
      if (errs.length >= MAX_ERRORS) return;
      const err = msg => { if (errs.length < MAX_ERRORS) errs.push({ path: path || '/', message: msg }); };
      if (s === true) return;
      if (s === false) { err('no value is allowed here (the schema is false)'); return; }
      if (s === null || typeof s !== 'object' || Array.isArray(s)) L.fail(`${spath || '#'}: a schema must be an object, true or false.`);
      const sp = spath || '#';
      const t = typeOf(x);

      if ('$ref' in s) check(resolve(s.$ref, sp), x, path, s.$ref, errs, depth + 1);
      if ('type' in s) {
        const list = Array.isArray(s.type) ? s.type : [s.type];
        for (const ty of list) if (!TYPES.includes(ty)) L.fail(`${sp}/type: "${ty}" is not a JSON Schema type. Use one of ${TYPES.join(', ')}.`);
        if (!list.some(ty => isType(ty, x))) err(`must be ${list.join(' or ')}, but is ${t === 'integer' ? 'a number' : t === 'array' ? 'an array' : t === 'object' ? 'an object' : t}`);
      }
      if ('enum' in s) {
        if (!Array.isArray(s.enum)) L.fail(`${sp}/enum must be a list.`);
        const c = canon(x);
        if (!s.enum.some(e => canon(e) === c)) err(`must be one of ${s.enum.map(show).join(', ')} (got ${show(x)})`);
      }
      if ('const' in s && canon(s.const) !== canon(x)) err(`must be exactly ${show(s.const)} (got ${show(x)})`);

      if (t === 'number' || t === 'integer') {
        if ('minimum' in s) {
          const m = numberKw(s, 'minimum', sp);
          if (s.exclusiveMinimum === true ? x <= m : x < m) err(`must be ${s.exclusiveMinimum === true ? 'more than' : 'at least'} ${m} (got ${x})`);
        }
        if ('maximum' in s) {
          const m = numberKw(s, 'maximum', sp);
          if (s.exclusiveMaximum === true ? x >= m : x > m) err(`must be ${s.exclusiveMaximum === true ? 'less than' : 'at most'} ${m} (got ${x})`);
        }
        if (typeof s.exclusiveMinimum === 'number' && x <= s.exclusiveMinimum) err(`must be more than ${s.exclusiveMinimum} (got ${x})`);
        if (typeof s.exclusiveMaximum === 'number' && x >= s.exclusiveMaximum) err(`must be less than ${s.exclusiveMaximum} (got ${x})`);
        if ('multipleOf' in s) {
          const m = numberKw(s, 'multipleOf', sp);
          if (!(m > 0)) L.fail(`${sp}/multipleOf must be greater than 0.`);
          const q = x / m;
          if (!Number.isFinite(q) || Math.abs(q - Math.round(q)) > 1e-9 * Math.max(1, Math.abs(q))) err(`must be a multiple of ${m} (got ${x})`);
        }
      }
      if (t === 'string') {
        const len = [...x].length;
        if ('minLength' in s && len < countKw(s, 'minLength', sp)) err(`must have at least ${s.minLength} character${s.minLength === 1 ? '' : 's'} (has ${len})`);
        if ('maxLength' in s && len > countKw(s, 'maxLength', sp)) err(`must have at most ${s.maxLength} character${s.maxLength === 1 ? '' : 's'} (has ${len})`);
        if ('pattern' in s) {
          if (typeof s.pattern !== 'string') L.fail(`${sp}/pattern must be text.`);
          if (!regex(s.pattern, sp + '/pattern').test(x)) err(`must match the pattern ${s.pattern} (got ${show(x)})`);
        }
        if ('format' in s && o.formats !== false) {
          const f = FORMATS[s.format];
          if (f && !f(x)) err(`is not a valid ${s.format} (got ${show(x)})`);
        }
      }
      if (t === 'array') {
        if ('minItems' in s && x.length < countKw(s, 'minItems', sp)) err(`must have at least ${s.minItems} item${s.minItems === 1 ? '' : 's'} (has ${x.length})`);
        if ('maxItems' in s && x.length > countKw(s, 'maxItems', sp)) err(`must have at most ${s.maxItems} item${s.maxItems === 1 ? '' : 's'} (has ${x.length})`);
        if (s.uniqueItems === true) {
          const seen = new Map();
          x.forEach((it, i) => { const c = canon(it); if (seen.has(c)) err(`items ${seen.get(c)} and ${i} are the same; items must be unique`); else seen.set(c, i); });
        }
        let tuple = null, rest;
        if (Array.isArray(s.prefixItems)) { tuple = s.prefixItems; rest = s.items; }
        else if (Array.isArray(s.items)) { tuple = s.items; rest = s.additionalItems; }
        else rest = s.items;
        x.forEach((it, i) => {
          if (tuple && i < tuple.length) check(tuple[i], it, ptr(path, i), `${sp}/${Array.isArray(s.prefixItems) ? 'prefixItems' : 'items'}/${i}`, errs, depth + 1);
          else if (rest !== undefined && rest !== false) check(rest, it, ptr(path, i), `${sp}/${tuple && !Array.isArray(s.prefixItems) ? 'additionalItems' : 'items'}`, errs, depth + 1);
        });
        const allowed = tuple ? tuple.length : 0;
        if (rest === false && x.length > allowed) err(`has ${x.length} item${x.length === 1 ? '' : 's'} but at most ${allowed} ${allowed === 1 ? 'is' : 'are'} allowed`);
        if ('contains' in s && !x.some(it => { const e = []; check(s.contains, it, path, sp + '/contains', e, depth + 1); return !e.length; })) err('must contain at least one item that matches "contains"');
      }
      if (t === 'object') {
        const keys = Object.keys(x);
        if ('required' in s) {
          if (!Array.isArray(s.required)) L.fail(`${sp}/required must be a list of property names.`);
          for (const k of s.required) if (!Object.prototype.hasOwnProperty.call(x, k)) err(`is missing the required property "${k}"`);
        }
        if ('minProperties' in s && keys.length < countKw(s, 'minProperties', sp)) err(`must have at least ${s.minProperties} propert${s.minProperties === 1 ? 'y' : 'ies'} (has ${keys.length})`);
        if ('maxProperties' in s && keys.length > countKw(s, 'maxProperties', sp)) err(`must have at most ${s.maxProperties} propert${s.maxProperties === 1 ? 'y' : 'ies'} (has ${keys.length})`);
        const props = s.properties && typeof s.properties === 'object' ? s.properties : {};
        const pats = s.patternProperties && typeof s.patternProperties === 'object' ? Object.keys(s.patternProperties) : [];
        for (const k of keys) {
          let matched = false;
          if (Object.prototype.hasOwnProperty.call(props, k)) { matched = true; check(props[k], x[k], ptr(path, k), `${sp}/properties/${k}`, errs, depth + 1); }
          for (const p of pats) if (regex(p, `${sp}/patternProperties`).test(k)) { matched = true; check(s.patternProperties[p], x[k], ptr(path, k), `${sp}/patternProperties/${p}`, errs, depth + 1); }
          if (!matched && 'additionalProperties' in s) {
            if (s.additionalProperties === false) err(`has the property "${k}", which is not allowed`);
            else check(s.additionalProperties, x[k], ptr(path, k), `${sp}/additionalProperties`, errs, depth + 1);
          }
        }
      }
      const sub = (sch, where) => { const e = []; check(sch, x, path, where, e, depth + 1); return e; };
      if ('allOf' in s) schemaList(s, 'allOf', sp).forEach((sch, i) => sub(sch, `${sp}/allOf/${i}`).forEach(e => errs.length < MAX_ERRORS && errs.push(e)));
      if ('anyOf' in s) {
        const results = schemaList(s, 'anyOf', sp).map((sch, i) => sub(sch, `${sp}/anyOf/${i}`));
        if (!results.some(e => !e.length)) err(`does not match any of the ${results.length} anyOf options (closest: ${closest(results)})`);
      }
      if ('oneOf' in s) {
        const results = schemaList(s, 'oneOf', sp).map((sch, i) => sub(sch, `${sp}/oneOf/${i}`));
        const ok = results.filter(e => !e.length).length;
        if (ok === 0) err(`does not match any of the ${results.length} oneOf options (closest: ${closest(results)})`);
        else if (ok > 1) err(`matches ${ok} of the oneOf options but must match exactly one`);
      }
      if ('not' in s && !sub(s.not, `${sp}/not`).length) err('must not match the "not" schema');
      if ('if' in s && (('then' in s) || ('else' in s))) {
        const pass = !sub(s.if, `${sp}/if`).length;
        const branch = pass ? s.then : s.else;
        if (branch !== undefined) sub(branch, `${sp}/${pass ? 'then' : 'else'}`).forEach(e => errs.length < MAX_ERRORS && errs.push(e));
      }
    }
    function closest(results) {
      const best = results.reduce((a, e) => (e.length < a.length ? e : a));
      return `${best[0].path} ${best[0].message}`;
    }

    /** List every keyword in the schema that this checker does not understand. */
    function walk(node, depth) {
      if (depth > 300 || node === null || typeof node !== 'object') return;
      if (Array.isArray(node)) { node.forEach(n => walk(n, depth + 1)); return; }
      for (const k of Object.keys(node)) if (!HANDLED.has(k) && !ANNOTATIONS.has(k)) ignored.add(k);
      if (typeof node.format === 'string' && o.formats === false) ignored.add('format (checks turned off)');
      else if (typeof node.format === 'string' && !FORMATS[node.format]) ignored.add(`format "${node.format}"`);
      for (const k of ['properties', 'patternProperties', 'definitions', '$defs']) if (node[k] && typeof node[k] === 'object') Object.values(node[k]).forEach(n => walk(n, depth + 1));
      for (const k of ['items', 'prefixItems', 'additionalItems', 'additionalProperties', 'contains', 'allOf', 'anyOf', 'oneOf', 'not', 'if', 'then', 'else']) if (k in node) walk(node[k], depth + 1);
    }
    walk(schema, 0);
    const errors = [];
    check(schema, data, '', '#', errors, 0);
    return { errors, ignored: [...ignored], capped: errors.length >= MAX_ERRORS };
  }

  const SCHEMA = JSON.stringify({
    type: 'object',
    required: ['name', 'age', 'email'],
    properties: {
      name: { type: 'string', minLength: 1 },
      age: { type: 'integer', minimum: 0, maximum: 130 },
      email: { type: 'string', format: 'email' },
      city: { enum: ['Karachi', 'Lahore', 'Islamabad', 'Other'] },
      tags: { type: 'array', items: { type: 'string' }, uniqueItems: true }
    },
    additionalProperties: false
  }, null, 2);
  const DATA = JSON.stringify({ name: 'Ayesha', age: 31.5, email: 'ayesha@example.com', city: 'Lahore', tags: ['admin', 'admin'] }, null, 2);

  const spec = {
    inputs: [
      { id: 'schema', label: 'JSON Schema', type: 'textarea', rows: 14, value: SCHEMA },
      { id: 'data', label: 'JSON to check', type: 'textarea', rows: 14, value: DATA },
      { id: 'formats', label: 'Check formats (date, email, uri, uuid, ipv4…)', type: 'checkbox', value: true },
      { id: 'limit', label: 'Show at most this many problems', type: 'number', value: '100' }
    ],
    compute(v) {
      const schema = parseJSON(v.schema, 'schema');
      if (schema === null || (typeof schema !== 'object' && typeof schema !== 'boolean') || Array.isArray(schema)) L.fail('The schema must be a JSON object (or true / false).');
      const data = parseJSON(v.data, 'JSON to check');
      const limitText = String(v.limit === undefined ? '' : v.limit).trim();
      if (limitText !== '' && !/^\d+$/.test(limitText)) L.fail('Enter a whole number for how many problems to show.');
      const limit = limitText === '' ? 100 : L.num(limitText, 'Problems to show', { min: 1, max: MAX_ERRORS, integer: true });
      const r = validate(schema, data, { formats: v.formats !== false });
      const n = r.errors.length;
      const shown = r.errors.slice(0, limit);
      return {
        items: [
          { label: 'Result', value: n ? `Not valid: ${n}${r.capped ? '+' : ''} problem${n === 1 ? '' : 's'}` : 'Valid: the JSON matches the schema' },
          { label: 'Top-level value', value: Array.isArray(data) ? `array of ${data.length} item${data.length === 1 ? '' : 's'}` : data === null ? 'null' : typeof data === 'object' ? `object with ${Object.keys(data).length} propert${Object.keys(data).length === 1 ? 'y' : 'ies'}` : typeof data },
          { label: 'Keywords not checked', value: r.ignored.length ? r.ignored.join(', ') : 'none (every keyword was checked)' }
        ],
        table: n ? { caption: n > shown.length ? `First ${shown.length} of ${n} problems` : 'Problems (path to the value, then what is wrong)', columns: ['Path', 'Problem'], rows: shown.map(e => [e.path, e.message]) } : undefined,
        note: 'Covers the common keywords of JSON Schema drafts 4 to 2020-12. Only references inside the same schema ($ref starting with #) are followed.'
      };
    }
  };
  return { meta, spec, validate, parseJSON };
});
