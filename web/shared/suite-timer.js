// Timers in a suite: a ring that fills, one Start button, and a link back to a timer that is still running on another page.
//
// The countdown itself is the app's own: while its Start box is ticked it asks to be worked out again through
// SmallRuntime.run(), as on its own page. Here that runs every timer that is on.
(function () {
  'use strict';
  const TIME = /\d+:\d\d(?::\d\d)?/, NS = 'http://www.w3.org/2000/svg', FULL = 2 * Math.PI * 92;
  /** "GET READY" -> "Get ready", "WORK · round 1 of 8" -> "Work · round 1 of 8". */
  const calm = s => String(s).replace(/^[A-Z][A-Z' ]+(?![a-z])/, x => x[0] + x.slice(1).toLowerCase());
  /** The main line of a running timer: { name, time, rest }, such as { name: 'Work · round 1 of 8', time: '0:40', rest: 'Squats' }. */
  function read(r) {
    const main = r.items[0], m = TIME.exec(main.value);
    return { name: calm(main.label), time: m ? m[0] : '', rest: m ? (main.value.slice(0, m.index) + ' ' + main.value.slice(m.index + m[0].length)).replace(/\s+/g, ' ').trim() : main.value };
  }

  /** kit: { el, dl, table, plan(box, result), problem(box, error), open(path), title(): the title of the page now shown, path(): where it is } */
  function create(kit) {
    const el = kit.el, on = new Map(); // path -> board
    const pill = el('button', { type: 'button', class: 'su-pill', hidden: true, onclick: () => kit.open(pill.getAttribute('data-path')) });
    window.SmallRuntime = { run() { [...on.values()].forEach(b => b.step()); } };

    let awake = null;
    /** Keeps the screen on during a workout, where the browser can. */
    function keepAwake(yes) {
      if (!yes) { if (awake) awake.then(l => l && l.release(), () => {}); awake = null; return; }
      if (!awake && navigator.wakeLock) awake = navigator.wakeLock.request('screen').catch(() => null);
    }
    document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'visible' && [...on.values()].some(b => b.live.awake)) { awake = null; keepAwake(true); } });

    function outside() {
      const away = [...on.entries()].find(([path, b]) => !b.live.auto && path !== kit.path());
      pill.hidden = !away;
      if (away) { pill.setAttribute('data-path', away[0]); pill.textContent = away[1].text; }
      const any = [...on.values()].find(b => !b.live.auto);
      document.title = any ? any.text : kit.title();
    }

    function ring(breathe) {
      const svg = document.createElementNS(NS, 'svg'), circle = cls => { const c = document.createElementNS(NS, 'circle'); [['cx', 100], ['cy', 100], ['r', 92], ['class', cls]].forEach(([k, v]) => c.setAttribute(k, v)); svg.appendChild(c); return c; };
      svg.setAttribute('viewBox', '0 0 200 200'); svg.setAttribute('aria-hidden', 'true');
      circle('su-ringtrack');
      const fill = circle('su-ringfill'), balloon = breathe ? el('i', { class: 'su-balloon' }) : null;
      fill.setAttribute('stroke-dasharray', FULL.toFixed(1));
      const label = el('span'), time = el('strong'), under = el('p', { class: 'su-ringunder' }), said = el('p', { class: 'su-sr', role: 'status' }), list = el('div');
      const face = el('div', { class: 'su-ring' }, [svg, balloon, el('div', { class: 'su-ringtext', role: 'timer' }, [label, time])]);
      let last = '';
      return { node: el('div', { class: 'su-live' }, [face, under, said, list]), show(r) {
        const x = read(r), b = (r.bars || [])[0], share = b ? Math.max(0, Math.min(1, b.value / (b.max || 1))) : 1;
        label.textContent = x.name; time.textContent = x.time; time.hidden = !x.time;
        under.textContent = x.rest; under.hidden = !x.rest;
        fill.setAttribute('stroke-dashoffset', (FULL * (1 - share)).toFixed(1));
        if (balloon) { const size = /^Breathe in/.test(x.name) ? share : /^Breathe out/.test(x.name) ? 1 - share : /^Hold/.test(x.name) ? null : 0; if (size !== null) balloon.style.transform = `scale(${(0.45 + 0.55 * size).toFixed(3)})`; }
        const now = x.time ? `${x.name}. ${x.rest}` : `${x.name}: ${x.rest}`;
        if (now !== last && !/\d+:\d\d/.test(now)) { said.textContent = now; last = now; } // a new step is read out, the seconds are not
        list.textContent = ''; list.appendChild(kit.dl(r.items.slice(1, 4)));
      } };
    }

    /**
     * The card of one timer. live: { start, stop, awake, auto }; auto runs by itself while its page is open (a fast in progress).
     * parts: [{ part }]; calc(p, on) is the app's result. A timer that is on keeps its card when its page is opened again.
     */
    function board(path, live, parts, calc) {
      const kept = on.get(path);
      if (kept && !live.auto) { kept.use(parts, calc); return kept; }
      const box = el('div', { class: 'su-rings' + (parts.length > 1 ? ' su-ringpair' : '') }), plan = el('div');
      const button = live.auto ? null : el('button', { type: 'button', class: 'su-btn su-go', onclick: () => (on.has(path) ? stop() : start()) });
      const node = el('section', { class: 'su-card su-timer', 'aria-label': 'Timer' }, [box, button, plan]);
      let rings = null;
      const empty = () => { box.textContent = ''; plan.textContent = ''; rings = null; };
      const titled = (p, child) => el('div', null, [parts.length > 1 ? el('h2', { text: p.part.name }) : null, child]);
      const label = () => { if (button) { button.textContent = on.has(path) ? 'Stop' : live.start || 'Start'; button.classList.toggle('su-stop', on.has(path)); } };
      function details(results) {
        results.forEach(r => { if (r.table) plan.appendChild(el('details', { class: 'su-more' }, [el('summary', { text: r.table.caption || 'Plan' }), kit.table(r.table)])); });
        const note = results[results.length - 1].note; if (note) plan.appendChild(el('p', { class: 'su-note', text: note }));
      }
      function paint(results) {
        if (!rings) { empty(); rings = parts.map(p => ring(p.part.breathe)); parts.forEach((p, i) => box.appendChild(titled(p, rings[i].node))); details(results); }
        results.forEach((r, i) => rings[i].show(r));
      }
      function trouble(e) { empty(); kit.problem(box, e); }
      const me = {
        node, live, text: '',
        use(newParts, newCalc) { parts = newParts; calc = newCalc; },
        step() {
          if (live.auto && !node.isConnected) { on.delete(path); return; }
          let results;
          try { results = parts.map(p => calc(p, true)); } catch (e) { on.delete(path); keepAwake(false); trouble(e); label(); outside(); return; }
          paint(results);
          if (live.auto) return;
          // What comes first is said in the page title and in the link on other pages.
          const next = results.map(r => ({ r, left: r.bars && r.bars[0] ? r.bars[0].max - r.bars[0].value : Infinity })).sort((a, b) => a.left - b.left)[0].r, x = read(next);
          me.text = x.time ? `${x.time} ${x.name}` : x.name;
          if (results.every(r => !(r.bars || []).length)) { on.delete(path); keepAwake(false); label(); }
          outside();
        },
        /** An edited setting changes the plan, so a running timer stops. */
        changed() { if (on.has(path) && !live.auto) stop(); },
        draw(bad) {
          if (bad) { on.delete(path); empty(); label(); return; }
          if (live.auto) { rings = null; try { paint(parts.map(p => calc(p, true))); on.set(path, me); } catch (e) { on.delete(path); trouble(e); } return; }
          if (on.has(path)) { label(); return; }
          idle(); label();
        }
      };
      function idle() {
        empty();
        let results;
        try { results = parts.map(p => calc(p, false)); } catch (e) { trouble(e); return; }
        // The first line of the app says to tick its Start box, which is a button here.
        results.forEach((r, i) => { const d = el('div', { class: 'su-result' }); kit.plan(d, { items: r.items.slice(1) }); box.appendChild(titled(parts[i], d)); });
        details(results); outside();
      }
      function start() {
        try { parts.forEach(p => calc(p, false)); } catch (e) { trouble(e); return; } // the app counts from the first run after an off one
        empty(); on.set(path, me); keepAwake(!!live.awake);
        me.step(); label();
        if (node.scrollIntoView && node.getBoundingClientRect().top < 0) node.scrollIntoView({ block: 'start' });
      }
      function stop() { on.delete(path); keepAwake(false); idle(); label(); outside(); }
      return me;
    }
    return { board, pill, outside };
  }
  window.SuiteTimer = { create, read };
})();
