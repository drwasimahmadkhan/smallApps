(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = { slug: 'interview-scorecard', name: 'Interview Scorecard', tagline: 'Score candidates on criteria',
    features: ['Your own criteria with weights (they need not add up to 100)', 'Score each candidate on a 1-5 or 1-10 scale, half marks allowed',
      'Weighted score, rank, strongest and weakest point for every candidate', 'Flags anyone below your minimum on any criterion, even with a high total', 'Ties share a rank; download the table as CSV'] };

  const SCALES = { 5: 5, 10: 10 };
  const str = x => String(x === undefined || x === null ? '' : x).trim();

  function parseCriteria(rows) {
    const out = [];
    (Array.isArray(rows) ? rows : []).forEach((r, i) => {
      const name = str(r.name), w = str(r.weight);
      if (!name && !w) return;
      if (!name) L.fail(`Criterion ${i + 1}: give it a name.`);
      if (name.length > 60) L.fail(`Criterion ${i + 1}: keep the name under 60 characters.`);
      const weight = L.num(w || '1', `the weight of ${name}`, { positive: true, max: 1000 });
      if (out.some(c => c.name.toLowerCase() === name.toLowerCase())) L.fail(`"${name}" is listed twice.`);
      out.push({ name, weight });
    });
    if (!out.length) L.fail('Add at least one criterion, like Communication.');
    if (out.length > 12) L.fail('Use at most 12 criteria: interviewers cannot judge more in one sitting.');
    return out;
  }

  /** Lines "Name: 4, 5, 3.5" with one score per criterion, in the criteria's order. */
  function parseCandidates(text, criteria, scale) {
    const out = [];
    String(text === undefined || text === null ? '' : text).split(/\r?\n/).forEach((raw, i) => {
      const line = raw.trim();
      if (!line) return;
      const colon = line.lastIndexOf(':');
      if (colon <= 0) L.fail(`Line ${i + 1}: write the name, a colon, then the scores, like "Ayesha: 4, 5, 3, 4".`);
      const name = line.slice(0, colon).trim();
      if (name.length > 60) L.fail(`Line ${i + 1}: keep the name under 60 characters.`);
      if (out.some(c => c.name.toLowerCase() === name.toLowerCase())) L.fail(`${name} is listed twice. Give each candidate one line.`);
      const parts = line.slice(colon + 1).split(/[,\s]+/).filter(Boolean);
      if (parts.length !== criteria.length) L.fail(`${name}: ${parts.length} score${parts.length === 1 ? '' : 's'} given but there ${criteria.length === 1 ? 'is 1 criterion' : `are ${criteria.length} criteria`}. Give one score for each, in order.`);
      const scores = parts.map((p, j) => {
        const s = L.num(p, `${name}'s ${criteria[j].name} score`, { min: 0, max: scale });
        if (Math.round(s * 2) !== s * 2) L.fail(`${name}'s ${criteria[j].name} score: use whole or half marks, like 3 or 3.5.`);
        return s;
      });
      out.push({ name, scores });
    });
    if (!out.length) L.fail('Add at least one candidate line, like "Ayesha: 4, 5, 3, 4".');
    if (out.length > 50) L.fail('Score at most 50 candidates at a time.');
    return out;
  }

  /** Weighted mean of the scores, ranks (ties share a rank) and flags below the minimum. */
  function score(criteria, candidates, scale, minimum) {
    const wsum = L.sum(criteria.map(c => c.weight));
    const res = candidates.map(c => {
      const total = L.sum(c.scores.map((s, j) => s * criteria[j].weight)) / wsum;
      const hi = Math.max(...c.scores), lo = Math.min(...c.scores);
      const best = criteria.filter((cr, j) => c.scores[j] === hi).map(cr => cr.name).join(', ');
      const worst = hi === lo ? '—' : criteria.filter((cr, j) => c.scores[j] === lo).map(cr => cr.name).join(', ');
      const below = minimum === null ? [] : criteria.filter((cr, j) => c.scores[j] < minimum).map(cr => cr.name);
      return { name: c.name, total, pct: total / scale * 100, best, worst, below, scores: c.scores };
    }).sort((a, b) => b.total - a.total);
    res.forEach((r, i) => { r.rank = i && Math.abs(r.total - res[i - 1].total) < 1e-9 ? res[i - 1].rank : i + 1; });
    return { res, wsum };
  }

  const spec = {
    inputs: [
      { id: 'criteria', label: 'Criteria and weights', type: 'rows', rowName: 'criterion', columns: [
        { id: 'name', label: 'Criterion', placeholder: 'Communication' }, { id: 'weight', label: 'Weight', type: 'number', value: '1' }],
        value: [{ name: 'Technical skills', weight: '40' }, { name: 'Communication', weight: '25' }, { name: 'Problem solving', weight: '20' }, { name: 'Team fit', weight: '15' }] },
      { id: 'scale', label: 'Score scale', type: 'select', value: '5', options: [{ value: '5', label: '0 to 5' }, { value: '10', label: '0 to 10' }] },
      { id: 'candidates', label: 'Candidates: name, colon, one score per criterion in order', type: 'textarea', rows: 6, wide: true,
        value: 'Ayesha Malik: 4, 5, 3, 4\nBilal Ahmed: 5, 2, 4, 3\nSana Raza: 3, 4, 5, 5' },
      { id: 'minimum', label: 'Minimum on every criterion (optional)', type: 'number', value: '3', help: 'Anyone scoring below this on any criterion is flagged, whatever their total.' }
    ],
    compute(v) {
      const scale = L.choice(SCALES, str(v.scale), 'score scale');
      const criteria = parseCriteria(v.criteria);
      const cands = parseCandidates(v.candidates, criteria, scale);
      const minimum = str(v.minimum) === '' ? null : L.num(v.minimum, 'Minimum score', { min: 0, max: scale });
      const { res, wsum } = score(criteria, cands, scale, minimum);
      const top = res.filter(r => r.rank === 1);
      const clear = res.filter(r => !r.below.length);
      const fmtS = n => L.fmt(n, 2) + ' / ' + scale;
      const items = [
        { label: top.length > 1 ? 'Tied first' : 'Highest score', value: top.map(t => `${t.name} (${fmtS(t.total)}, ${L.pct(t.pct, 1)})`).join(', ') },
        { label: 'Lead over the next', value: res.length > 1 && top.length === 1 ? `${L.fmt(res[0].total - res[1].total, 2)} points ahead of ${res[1].name}` + (res[0].total - res[1].total < 0.25 ? ' (close: compare notes before deciding)' : '') : '—' },
        { label: 'Highest with no score below the minimum', value: minimum === null ? 'No minimum set' : clear.length ? `${clear[0].name} (${fmtS(clear[0].total)})` : 'Nobody' },
        { label: 'Weights', value: criteria.map(c => `${c.name} ${L.pct(c.weight / wsum * 100, 1)}`).join(', ') }
      ];
      return {
        items,
        table: { caption: 'Ranking', columns: ['Rank', 'Candidate', 'Score', '% of top mark', 'Strongest', 'Weakest', 'Below minimum'],
          rows: res.map(r => [r.rank, r.name, fmtS(r.total), L.pct(r.pct, 1), r.best, r.worst, r.below.length ? r.below.join(', ') : '—']) },
        bars: res.map(r => ({ label: r.name, value: r.pct, max: 100, display: L.pct(r.pct, 1) })),
        note: 'Score each candidate straight after their interview, against the same criteria, before comparing. The score supports a decision; it does not make it.'
      };
    }
  };
  return { meta, spec, parseCriteria, parseCandidates, score };
});
