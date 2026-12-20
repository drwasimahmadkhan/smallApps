(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'expense-category-analyzer', name: 'Expense Category Analyzer', tagline: 'Paste transactions and get totals per category',
    features: ['Paste from a spreadsheet, a CSV or a bank statement (tab, comma or semicolon)', 'Categories from a column or from your own keyword rules', 'Amounts like Rs 1,250, (1,250), 1,250 DR are understood', 'Choose whether negatives, positives or all amounts are spending', 'Total, count, share and average per category']
  };

  const OTHER = 'Other (no rule matched)';

  /** Parse a money amount. Returns NaN when the text is not an amount. */
  function parseAmount(text) {
    let s = String(text === undefined || text === null ? '' : text).trim();
    if (!s) return NaN;
    let sign = 1;
    const dc = /\s*\b(dr|cr)\.?$/i.exec(s);
    if (dc) { if (dc[1].toLowerCase() === 'dr') sign = -1; s = s.slice(0, dc.index).trim(); }
    if (/^\(.*\)$/.test(s)) { sign = -sign; s = s.slice(1, -1).trim(); }
    s = s.replace(/^([-+]?)\s*(rs\.?|pkr|₨)\s*/i, '$1').replace(/^(rs\.?|pkr|₨)\s*/i, '');
    // 1,250,000 (international) or 12,50,000 (lakh grouping, common in Pakistan)
    if (!/^[-+]?(\d{1,3}(,\d{3})+|\d{1,2}(,\d{2})+,\d{3}|\d+)(\.\d+)?$|^[-+]?\.\d+$/.test(s)) return NaN;
    const n = Number(s.replace(/,/g, ''));
    return Number.isFinite(n) ? sign * n : NaN;
  }

  function isDate(s) { return /^\d{1,4}[-/.]\d{1,2}[-/.]\d{1,4}$/.test(String(s).trim()) || /^\d{1,2}[- ][A-Za-z]{3}[- ]\d{2,4}$/.test(String(s).trim()); }

  /** "1,250" split by a comma delimiter comes back as ["1", "250"]; join such pieces again. */
  function mergeThousands(fields) {
    const out = [];
    for (const f of fields) {
      const prev = out.length ? out[out.length - 1] : null;
      if (prev !== null && /^\d{3}(\.\d+)?\)?$/.test(f.trim()) && /^[-+(]?\s*((rs\.?|pkr)\s*)?[-+]?\d{1,3}(,\d{3})*$/i.test(prev.trim())) out[out.length - 1] = prev + ',' + f.trim();
      else out.push(f);
    }
    return out;
  }

  /** Rules: "keyword, keyword => Category" per line. */
  function parseRules(text) {
    return L.lines(text).map(l => l.trim()).filter(l => l && !l.startsWith('#')).map((l, i) => {
      const k = l.indexOf('=>');
      if (k < 0) L.fail(`Rule line ${i + 1}: write it as  keyword, keyword => Category`);
      const cat = l.slice(k + 2).trim();
      const words = l.slice(0, k).split(',').map(w => w.trim().toLowerCase()).filter(Boolean);
      if (!cat) L.fail(`Rule line ${i + 1}: add a category name after =>`);
      if (!words.length) L.fail(`Rule line ${i + 1}: add at least one keyword before =>`);
      return { words, cat };
    });
  }

  const HEAD = {
    amount: /^(amount|amt|value|transaction amount)$/i,
    debit: /^(debit|debits|dr|debit amount|withdrawal|withdrawals|money out|paid out)$/i,
    credit: /^(credit|credits|cr|deposit|deposits|credit amount|money in|paid in)$/i,
    desc: /^(description|details|detail|narration|particulars|memo|payee|merchant|item|transaction|remarks)$/i,
    cat: /^(category|type|group)$/i,
    date: /^(date|txn date|transaction date|value date|posting date)$/i
  };

  /** Turn pasted text into [{line, desc, amount, cat}] plus skipped line numbers. */
  function parseTransactions(text) {
    const src = String(text || '');
    if (src.length > 2000000) L.fail('The text is too long. Paste at most 2 MB.');
    const raw = L.lines(src);
    const nonEmpty = raw.filter(l => l.trim());
    if (!nonEmpty.length) L.fail('Paste some transactions first, one per line.');
    const delim = nonEmpty.some(l => l.includes('\t')) ? '\t' : (nonEmpty[0].split(';').length > nonEmpty[0].split(',').length ? ';' : ',');
    let cols = null;
    const out = [], skipped = [];
    raw.forEach((line, idx) => {
      if (!line.trim()) return;
      let fields;
      try { fields = L.parseCSV(line, delim)[0] || []; } catch (e) { skipped.push(idx + 1); return; }
      if (delim === ',') fields = mergeThousands(fields);
      fields = fields.map(f => f.trim());
      if (!cols && out.length === 0 && fields.some(f => HEAD.amount.test(f) || HEAD.debit.test(f) || HEAD.desc.test(f)) && fields.every(f => Number.isNaN(parseAmount(f)))) {
        cols = {};
        fields.forEach((f, i) => { for (const k of Object.keys(HEAD)) if (cols[k] === undefined && HEAD[k].test(f)) cols[k] = i; });
        if (cols.amount === undefined && cols.debit === undefined) L.fail('The header row has no Amount or Debit column.');
        cols.spendCol = cols.amount !== undefined ? cols.amount : cols.debit;
        cols.isDebit = cols.amount === undefined;
        return;
      }
      let amount, desc, cat, credit = NaN, force = false;
      if (cols) {
        amount = parseAmount(fields[cols.spendCol]);
        force = cols.isDebit;
        if (cols.credit !== undefined) credit = parseAmount(fields[cols.credit]);
        desc = cols.desc !== undefined ? fields[cols.desc] || '' : fields.filter((f, i) => i !== cols.spendCol && i !== cols.date && i !== cols.cat && i !== cols.credit && Number.isNaN(parseAmount(f))).join(' ');
        cat = cols.cat !== undefined ? fields[cols.cat] || '' : '';
        if (Number.isNaN(amount) && String(fields[cols.spendCol] || '').trim() === '' && !Number.isNaN(credit)) { out.push({ line: idx + 1, desc, amount: 0, credit: Math.abs(credit), cat, force }); return; }
      } else {
        let ai = -1;
        for (let i = fields.length - 1; i >= 0; i--) if (!Number.isNaN(parseAmount(fields[i])) && !isDate(fields[i])) { ai = i; break; }
        if (ai < 0) { skipped.push(idx + 1); return; }
        amount = parseAmount(fields[ai]);
        const before = fields.slice(0, ai).filter(f => f && !isDate(f));
        desc = before.sort((a, b) => b.length - a.length)[0] || '';
        const after = fields.slice(ai + 1).filter(f => f && Number.isNaN(parseAmount(f)));
        cat = after[0] || '';
      }
      if (Number.isNaN(amount)) { skipped.push(idx + 1); return; }
      out.push({ line: idx + 1, desc, amount, credit: 0, cat, force });
    });
    return { rows: out, skipped };
  }

  /**
   * Group spending by category. mode: 'all' (every amount is spending, sign ignored),
   * 'neg' (negative amounts are spending, positives are income), 'pos' (positive are spending, negatives are refunds).
   * Amounts from a Debit/Withdrawal column are always spending; a Credit column is always left out.
   */
  function analyse(rows, rules, mode) {
    const groups = new Map();
    let ignored = 0, ignoredTotal = 0, total = 0, count = 0;
    for (const r of rows) {
      if (r.credit) { ignored++; ignoredTotal += r.credit; }
      if (r.amount === 0) continue;
      let spend;
      if (mode === 'all' || r.force) spend = Math.abs(r.amount);
      else if (mode === 'neg') spend = r.amount < 0 ? -r.amount : 0;
      else spend = r.amount > 0 ? r.amount : 0;
      if (!spend) { ignored++; ignoredTotal += Math.abs(r.amount); continue; }
      let cat = r.cat;
      if (!cat) {
        const d = r.desc.toLowerCase();
        const hit = rules.find(rule => rule.words.some(w => d.includes(w)));
        cat = hit ? hit.cat : OTHER;
      }
      const key = cat.toLowerCase();
      if (!groups.has(key)) groups.set(key, { cat, count: 0, cents: 0 });
      const g = groups.get(key);
      g.count++; g.cents += Math.round(spend * 100);
      total += Math.round(spend * 100); count++;
    }
    const list = [...groups.values()].map(g => ({ cat: g.cat, count: g.count, total: g.cents / 100 })).sort((a, b) => b.total - a.total || a.cat.localeCompare(b.cat));
    return { list, total: total / 100, count, ignored, ignoredTotal };
  }

  const SAMPLE = ['Date,Description,Amount', '2026-11-01,K-Electric bill,8450', '2026-11-02,Foodpanda order,1250', '2026-11-03,Careem ride,640',
    '2026-11-05,Imtiaz Supermarket,"12,300"', '2026-11-07,PSO petrol,5000', '2026-11-09,Netflix,1100', '2026-11-12,Foodpanda order,980',
    '2026-11-15,Sui Gas bill,2300', '2026-11-18,Daraz order,3499', '2026-11-20,Careem ride,410'].join('\n');
  const RULES = ['K-Electric, Sui Gas, PTCL, water bill => Utilities', 'Foodpanda, restaurant, cafe => Eating out', 'Imtiaz, Carrefour, Metro, grocery => Groceries',
    'Careem, Uber, InDrive, Bykea => Transport', 'PSO, Shell, petrol => Fuel', 'Netflix, Spotify, YouTube => Subscriptions'].join('\n');

  const spec = {
    inputs: [
      { id: 'data', label: 'Transactions (one per line: date, description, amount, optional category)', type: 'textarea', rows: 10, wide: true, value: SAMPLE },
      { id: 'rules', label: 'Category rules (keywords => Category, one rule per line)', type: 'textarea', rows: 6, wide: true, value: RULES, help: 'A transaction goes to the first rule with a keyword found in its description. A category column in the data wins over rules.' },
      { id: 'mode', label: 'Which amounts are spending', type: 'select', value: 'all', options: [
        { value: 'all', label: 'All amounts (ignore the sign)' }, { value: 'neg', label: 'Negative amounts (bank statement: money out is minus)' }, { value: 'pos', label: 'Positive amounts (negatives are refunds)' }] }
    ],
    compute(v) {
      if (!['all', 'neg', 'pos'].includes(v.mode)) L.fail('Choose which amounts count as spending.');
      const rules = parseRules(v.rules);
      const { rows, skipped } = parseTransactions(v.data);
      if (!rows.length) L.fail('No line has an amount. Put the amount in its own column, for example: 2026-11-01, Groceries, 2500');
      const a = analyse(rows, rules, v.mode);
      if (!a.count) L.fail('None of the amounts count as spending with this choice. Try another option for "Which amounts are spending".');
      const top = a.list[0];
      const other = a.list.find(g => g.cat === OTHER);
      const notes = [];
      if (skipped.length) notes.push(`Skipped ${skipped.length} line${skipped.length === 1 ? '' : 's'} with no amount: line ${skipped.slice(0, 10).join(', ')}${skipped.length > 10 ? ', …' : ''}.`);
      notes.push('Keywords match anywhere in the description, ignoring case. Amounts with a comma for thousands need quotes in a comma-separated paste, or paste from a spreadsheet (tabs).');
      return {
        items: [
          { label: 'Total spending', value: L.fmt(a.total) },
          { label: 'Transactions counted', value: String(a.count) },
          { label: 'Biggest category', value: `${top.cat}: ${L.fmt(top.total)} (${L.pct(top.total / a.total * 100, 1)})` },
          { label: 'Not matched by any rule', value: other ? `${L.fmt(other.total)} in ${other.count} transaction${other.count === 1 ? '' : 's'}` : 'none' },
          { label: 'Left out (income, refunds or credits)', value: a.ignored ? `${a.ignored}, totalling ${L.fmt(a.ignoredTotal)}` : 'none' },
          { label: 'Average per transaction', value: L.fmt(a.total / a.count) }
        ],
        bars: a.list.map(g => ({ label: g.cat, value: g.total, display: L.fmt(g.total, 0) })),
        table: {
          caption: 'Spending per category',
          columns: ['Category', 'Transactions', 'Total', 'Share', 'Average'],
          rows: a.list.map(g => [g.cat, String(g.count), L.fmt(g.total), L.pct(g.total / a.total * 100, 1), L.fmt(g.total / g.count)])
        },
        note: notes.join(' ')
      };
    }
  };
  return { meta, spec, parseAmount, parseTransactions, parseRules, analyse, mergeThousands };
});
