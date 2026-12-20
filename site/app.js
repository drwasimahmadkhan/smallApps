/* smallApps showcase: loads catalog/ideas.json and renders a searchable, filterable grid. */
(function () {
  'use strict';
  var REPO = 'https://github.com/drwasimahmadkhan/smallApps';
  var PAGE = 60;
  var LABEL = { windows: 'Windows', web: 'Web', android: 'Android' };
  var state = { platform: 'all', category: 'all', status: 'built', q: '', shown: PAGE };
  var ideas = [];

  function $(id) { return document.getElementById(id); }
  function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text !== undefined) e.textContent = text; return e; }
  document.getElementById('repo-link').href = REPO;

  // Restore filters from the URL hash so views are shareable: #web/Finance/built?q=loan
  function readHash() {
    var raw = location.hash.replace(/^#/, '');
    var h;
    try { h = decodeURIComponent(raw); } catch (e) { h = raw; }
    if (!h || h === 'apps' || h === 'about') return;
    var parts = h.split('?'); var segs = parts[0].split('/');
    if (segs[0] && (segs[0] === 'all' || LABEL[segs[0]])) state.platform = segs[0];
    if (segs[1]) state.category = segs[1];
    if (segs[2] && /^(all|built|planned)$/.test(segs[2])) state.status = segs[2];
    if (parts[1] && parts[1].indexOf('q=') === 0) state.q = parts[1].slice(2);
  }
  function writeHash() {
    var h = state.platform + '/' + state.category + '/' + state.status + (state.q ? '?q=' + state.q : '');
    history.replaceState(null, '', '#' + encodeURIComponent(h).replace(/%2F/g, '/').replace(/%3F/g, '?').replace(/%3D/g, '='));
  }

  function norm(s) { return String(s).toLowerCase().normalize('NFKD').replace(/[̀-ͯ]/g, ''); }

  function matches(i) {
    if (state.platform !== 'all' && i.platform !== state.platform) return false;
    if (state.category !== 'all' && i.category !== state.category) return false;
    if (state.status !== 'all' && i.status !== state.status) return false;
    if (state.q) {
      var hay = norm(i.name + ' ' + i.tagline + ' ' + i.category + ' ' + i.platform);
      return norm(state.q).split(/\s+/).filter(Boolean).every(function (w) { return hay.indexOf(w) !== -1; });
    }
    return true;
  }

  function card(i) {
    var c = el('article', 'card');
    var meta = el('div', 'meta');
    meta.appendChild(el('span', 'badge p-' + i.platform, LABEL[i.platform]));
    meta.appendChild(el('span', 'badge s-' + i.status, i.status === 'built' ? 'Built' : 'Planned'));
    meta.appendChild(el('span', 'cat', i.category));
    c.appendChild(meta);
    c.appendChild(el('h3', null, i.name));
    c.appendChild(el('p', null, i.tagline));
    if (i.status === 'built') {
      var a = el('div', 'actions');
      if (i.platform === 'web') {
        var open = el('a', 'btn primary', 'Open app'); open.href = i.path + '/'; a.appendChild(open);
      } else {
        // No release is published yet, so point to the newest passing CI run, whose artifacts hold the files.
        var dl = el('a', 'btn primary', i.platform === 'windows' ? 'Get the .exe' : 'Get the APK');
        dl.href = REPO + '/actions/workflows/ci.yml?query=branch%3Amain+is%3Asuccess'; dl.rel = 'noopener'; a.appendChild(dl);
      }
      var src = el('a', 'btn', 'Code'); src.href = REPO + '/tree/main/' + i.path; src.rel = 'noopener'; a.appendChild(src);
      c.appendChild(a);
    }
    return c;
  }

  var PLATFORMS = ['all', 'windows', 'web', 'android'];
  function selectPlatform(p) { state.platform = p; state.category = 'all'; state.shown = PAGE; update(); }
  function focusTab(p) { var b = document.getElementById('tab-' + p); if (b && b.focus) b.focus(); }
  function renderTabs() {
    var tabs = $('platform-tabs'); tabs.textContent = '';
    PLATFORMS.forEach(function (p, i) {
      var selected = state.platform === p;
      var b = el('button', 'tab', p === 'all' ? 'All' : LABEL[p]);
      b.type = 'button'; b.id = 'tab-' + p;
      b.setAttribute('role', 'tab');
      b.setAttribute('aria-selected', String(selected));
      b.setAttribute('aria-controls', 'grid');
      b.tabIndex = selected ? 0 : -1;
      b.onclick = function () { selectPlatform(p); focusTab(p); };
      b.onkeydown = function (e) {
        var n = -1;
        if (e.key === 'ArrowRight' || e.key === 'ArrowDown') n = (i + 1) % PLATFORMS.length;
        else if (e.key === 'ArrowLeft' || e.key === 'ArrowUp') n = (i - 1 + PLATFORMS.length) % PLATFORMS.length;
        else if (e.key === 'Home') n = 0;
        else if (e.key === 'End') n = PLATFORMS.length - 1;
        else if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); selectPlatform(p); focusTab(p); return; }
        else return;
        e.preventDefault();
        selectPlatform(PLATFORMS[n]);
        focusTab(PLATFORMS[n]);
      };
      tabs.appendChild(b);
    });
    var grid = $('grid');
    if (grid) grid.setAttribute('aria-labelledby', 'tab-' + state.platform);
  }

  function renderChips() {
    var box = $('categories'); box.textContent = '';
    var counts = {};
    ideas.forEach(function (i) {
      if ((state.platform === 'all' || i.platform === state.platform) && (state.status === 'all' || i.status === state.status)) counts[i.category] = (counts[i.category] || 0) + 1;
    });
    var cats = Object.keys(counts).sort();
    if (state.category !== 'all' && !counts[state.category]) state.category = 'all';
    [['all', 'All categories']].concat(cats.map(function (c) { return [c, c + ' · ' + counts[c]]; })).forEach(function (pair) {
      var b = el('button', 'chip', pair[1]); b.type = 'button';
      b.setAttribute('aria-pressed', String(state.category === pair[0]));
      b.onclick = function () { state.category = pair[0]; state.shown = PAGE; update(); };
      box.appendChild(b);
    });
  }

  function renderStats(summary) {
    var box = $('stats'); box.textContent = '';
    function stat(big, small, frac) {
      var s = el('div', 'stat'); s.appendChild(el('b', null, big)); s.appendChild(el('span', null, small));
      if (frac !== undefined) { var bar = el('div', 'bar'); var i = el('i'); i.style.width = Math.max(1, Math.round(frac * 100)) + '%'; bar.appendChild(i); s.appendChild(bar); }
      box.appendChild(s);
    }
    stat(String(summary.total), 'curated app ideas');
    stat(String(summary.built), 'built and tested', summary.built / summary.total);
    Object.keys(summary.by_platform).forEach(function (p) {
      var v = summary.by_platform[p];
      stat(v.built + ' / ' + v.total, v.label + ' apps built', v.built / v.total);
    });
    $('foot-built').textContent = summary.built + ' of ' + summary.total + ' apps built';
  }

  function update() {
    renderTabs(); renderChips(); writeHash();
    var list = ideas.filter(matches);
    var grid = $('grid'); grid.textContent = '';
    list.slice(0, state.shown).forEach(function (i) { grid.appendChild(card(i)); });
    if (!list.length) grid.appendChild(el('p', 'empty', state.status === 'built' ? 'No built apps match yet. Try "All apps".' : 'No apps match your search.'));
    var count = $('count');
    count.setAttribute('role', 'status');
    count.setAttribute('aria-live', 'polite');
    count.textContent = list.length + (list.length === 1 ? ' app' : ' apps');
    $('more').hidden = list.length <= state.shown;
    $('status').value = state.status;
    if ($('q').value !== state.q) $('q').value = state.q;
  }

  $('more').onclick = function () { state.shown += PAGE; update(); };
  $('status').onchange = function (e) { state.status = e.target.value; state.shown = PAGE; update(); };
  var t;
  $('q').oninput = function (e) { clearTimeout(t); t = setTimeout(function () { state.q = e.target.value.trim(); state.shown = PAGE; update(); }, 120); };

  try { readHash(); } catch (e) { /* ignore malformed hash */ }
  fetch('catalog/ideas.json').then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); }).then(function (data) {
    ideas = data.ideas;
    renderStats(data.summary);
    update();
  }).catch(function () {
    $('grid').appendChild(el('p', 'empty', 'Could not load the catalog. Open this page through a web server (npm run serve in web/).'));
  });
})();
