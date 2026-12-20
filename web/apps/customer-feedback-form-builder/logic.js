(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'customer-feedback-form-builder', name: 'Customer Feedback Form Builder', tagline: 'Simple feedback forms to print',
    features: ['Question types: 1 to 5 rating, yes or no, pick one, 0 to 10 recommend score, and written answers', 'Lays the form out to your line width, ready to print and hand out',
      'Optional date, bill number and contact lines', 'Says whether it fits on one A4 page and how long it takes to fill in', 'A tally-sheet layout (one column per question) for typing the answers into a spreadsheet'] };

  const TYPES = { rating: 'Rating 1 to 5', yesno: 'Yes or no', choice: 'Pick one (list the options)', nps: 'Recommend score 0 to 10', text: 'Written answer' };
  // Rough seconds to answer each kind of question, for the time estimate.
  const SECONDS = { rating: 10, yesno: 5, choice: 10, nps: 10, text: 45 };
  const A4_LINES = 60; // about 60 lines of 10-point fixed-width text fit on an A4 page with margins
  const str = x => String(x === undefined || x === null ? '' : x).trim().replace(/\s+/g, ' ');

  function wrap(text, width) {
    const out = [];
    let line = '';
    for (let w of text.split(' ').filter(Boolean)) {
      while (w.length > width) { if (line) { out.push(line); line = ''; } out.push(w.slice(0, width)); w = w.slice(width); }
      if (!w) continue;
      if (!line) line = w; else if (line.length + 1 + w.length <= width) line += ' ' + w; else { out.push(line); line = w; }
    }
    if (line) out.push(line);
    return out;
  }

  /** Answer boxes laid out in rows no wider than `width`, after an indent. */
  function boxes(cells, width, indent, gap) {
    const sep = ' '.repeat(gap === undefined ? 3 : gap);
    const out = [];
    let line = '';
    for (const c of cells) {
      if (line && indent + line.length + sep.length + c.length > width) { out.push(' '.repeat(indent) + line); line = c; }
      else line = line ? line + sep + c : c;
    }
    if (line) out.push(' '.repeat(indent) + line);
    return out;
  }

  function parseQuestions(rows) {
    const out = [];
    (Array.isArray(rows) ? rows : []).forEach((r, i) => {
      const q = str(r.q), opts = str(r.options);
      if (!q && !opts) return;
      if (!q) L.fail(`Question ${i + 1}: write the question.`);
      if (q.length > 150) L.fail(`Question ${i + 1}: keep it under 150 characters.`);
      const type = str(r.type) || 'rating';
      L.choice(TYPES, type, `answer type for question ${i + 1}`);
      let options = [];
      if (type === 'choice') {
        options = opts.split(/[/,;]+/).map(s => s.trim()).filter(Boolean);
        if (options.length < 2 || options.length > 8) L.fail(`Question ${i + 1} (${q.slice(0, 40)}): give 2 to 8 options, separated by / or commas.`);
        if (options.some(o => o.length > 30)) L.fail(`Question ${i + 1}: keep each option under 30 characters.`);
      }
      out.push({ q, type, options });
    });
    if (!out.length) L.fail('Add at least one question.');
    if (out.length > 25) L.fail('Keep the form to 25 questions or fewer: long forms do not get filled in.');
    return out;
  }

  function build(v) {
    const biz = str(v.business);
    if (!biz) L.fail('Write the business name.');
    if (biz.length > 60) L.fail('Keep the business name under 60 characters.');
    const title = str(v.title).slice(0, 80), intro = str(v.intro).slice(0, 300);
    const width = L.num(str(v.width) || '70', 'Line width', { integer: true, min: 40, max: 100 });
    const textLines = L.num(str(v.textLines) || '2', 'Lines for written answers', { integer: true, min: 1, max: 8 });
    const qs = parseQuestions(v.questions);
    const center = s => wrap(s, width).map(l => ' '.repeat(Math.floor((width - l.length) / 2)) + l);
    const lines = center(biz.toUpperCase());
    if (title) lines.push(...center(title));
    if (intro) lines.push('', ...wrap(intro, width));
    if (v.dateLine) lines.push('', ...boxes(['Date: ______________', 'Bill / table no: ______________'], width, 0, 5));
    qs.forEach((x, i) => {
      const num = `${i + 1}. `;
      lines.push('');
      wrap(x.q, width - num.length).forEach((l, j) => lines.push((j ? ' '.repeat(num.length) : num) + l));
      const ind = num.length;
      if (x.type === 'rating') lines.push(...boxes(['Poor', '[1]', '[2]', '[3]', '[4]', '[5]', 'Excellent'], width, ind, 2));
      else if (x.type === 'nps') lines.push(...boxes(['Not likely', ...Array.from({ length: 11 }, (_, k) => `[${k}]`), 'Very likely'], width, ind, 1));
      else if (x.type === 'yesno') lines.push(...boxes(['[ ] Yes', '[ ] No'], width, ind));
      else if (x.type === 'choice') lines.push(...boxes(x.options.map(o => '[ ] ' + o), width, ind));
      else for (let k = 0; k < textLines; k++) lines.push(' '.repeat(ind) + '_'.repeat(width - ind));
    });
    if (v.contact) lines.push('', ...boxes(['Name (optional): ____________________', 'Phone (optional): ________________'], width, 0, 3));
    lines.push('', ...center('Thank you! Please hand this to our staff.'));
    const secs = L.sum(qs.map(x => SECONDS[x.type]));
    return { lines: lines.map(l => l.replace(/\s+$/, '')), qs, secs };
  }

  const spec = {
    inputs: [
      { id: 'business', label: 'Business name', type: 'text', value: 'Lahori Darbar' },
      { id: 'title', label: 'Form title', type: 'text', value: 'We value your feedback' },
      { id: 'intro', label: 'Short introduction (optional)', type: 'text', wide: true, value: 'Please take one minute to tell us about your visit today.' },
      { id: 'questions', label: 'Questions', type: 'rows', rowName: 'question', columns: [
        { id: 'q', label: 'Question', placeholder: 'How was the food?' },
        { id: 'type', label: 'Answer type', type: 'select', value: 'rating', options: Object.keys(TYPES).map(k => ({ value: k, label: TYPES[k] })) },
        { id: 'options', label: 'Options for "pick one" (separate with /)', placeholder: 'Dine-in / Takeaway' }],
        value: [
          { q: 'How was the taste of the food?', type: 'rating', options: '' },
          { q: 'How was the service?', type: 'rating', options: '' },
          { q: 'How clean was the restaurant?', type: 'rating', options: '' },
          { q: 'How did you order today?', type: 'choice', options: 'Dine-in / Takeaway / Home delivery' },
          { q: 'How likely are you to recommend us to a friend?', type: 'nps', options: '' },
          { q: 'Was your order ready on time?', type: 'yesno', options: '' },
          { q: 'What could we do better?', type: 'text', options: '' }] },
      { id: 'textLines', label: 'Lines for each written answer', type: 'number', value: '2' },
      { id: 'width', label: 'Line width (characters, 40 to 100)', type: 'number', value: '70' },
      { id: 'dateLine', label: 'Add date and bill number lines', type: 'checkbox', value: true },
      { id: 'contact', label: 'Add optional name and phone line', type: 'checkbox', value: true }
    ],
    compute(v) {
      const f = build(v);
      const n = f.lines.length;
      const m = Math.floor(f.secs / 60), s = f.secs % 60;
      const answers = { rating: '1 to 5', nps: '0 to 10', yesno: 'Yes or No', text: 'Written text' };
      return {
        items: [
          { label: 'Questions', value: String(f.qs.length) },
          { label: 'Time to fill in (rough)', value: (m ? `${m} min ` : '') + (s ? `${s} sec` : '').trim() || '0 sec' },
          { label: 'Printed length', value: `${n} lines: ` + (n <= A4_LINES ? 'fits on one A4 page' : `about ${Math.ceil(n / A4_LINES)} A4 pages; cut questions or written lines to fit one`) }
        ],
        text: f.lines.join('\n'), filename: 'feedback-form.txt',
        table: { caption: 'Tally sheet: one column per question when you type up the answers', columns: ['Column', 'Question', 'Record as'],
          rows: f.qs.map((x, i) => ['Q' + (i + 1), x.q, x.type === 'choice' ? x.options.join(' / ') : answers[x.type]]) },
        note: 'Print the form and cut or fold as needed. Download the CSV to get the tally-sheet headings for a spreadsheet.'
      };
    }
  };
  return { meta, spec, build, boxes, parseQuestions };
});
