// The pages of the Design Studio: each tab shows its app as the app's own page does (shared/runtime.js, every option
// included), and the photo tools share one picture, chosen once. Starts the page.
(function () {
  'use strict';
  const L = window.SmallLib, T = window.SuiteTools, { el, start } = window.SuiteUI;
  const app = slug => window.SmallApps[slug];
  const KEY = 'smallapps:suite:' + T.meta.id + ':'; // + an app's slug: its settings here, apart from its own page's
  const MAX_BYTES = 60 * 1024 * 1024;

  // ---------- the one picture ----------
  // Kept in this page only, like a picture on an app's own page: never saved, never uploaded.
  // image: what the photo tools get ({ width, height, data, name, type, size }, or '' for none); bytes: the file itself, for EXIF.
  const pic = { name: '', size: 0, image: '', bytes: '', problem: '', busy: false, thumb: null };
  const views = new Map(); // 'tool/tab' → { node, box, parts: [{ handle, picture }] }: a page is made once and kept, so a recording or a drawing goes on
  let ticket = 0, homeBox = null;

  /** Shows the picture in every picture box, and hands it to the apps on the page now. A page out of sight gets it when it
   *  is opened again, so a large photo is not worked on by a dozen tools at once. */
  function share() {
    views.forEach(v => { if (v.box) v.box.draw(); v.stale = true; if (v.node.isConnected) refresh(v); });
    if (homeBox) homeBox.draw();
  }
  function refresh(v) {
    if (!v.stale) return;
    v.stale = false;
    v.parts.forEach(p => { if (p.picture) p.handle.give(p.picture, givenFor(p.picture)); });
  }
  const givenFor = kind => (kind === 'file' ? pic.bytes : pic.image);

  /** A small copy of the picture, drawn once, for the picture boxes. */
  function thumbnail(img) {
    if (typeof window.CanvasRenderingContext2D !== 'function' || typeof window.ImageData !== 'function') return null; // no canvas: no small copy
    try {
      const big = document.createElement('canvas'), ctx = big.getContext('2d');
      if (!ctx) return null;
      big.width = img.width; big.height = img.height;
      ctx.putImageData(new window.ImageData(img.data, img.width, img.height), 0, 0);
      const s = Math.min(1, 160 / Math.max(img.width, img.height)), small = document.createElement('canvas');
      small.width = Math.max(1, Math.round(img.width * s)); small.height = Math.max(1, Math.round(img.height * s));
      small.getContext('2d').drawImage(big, 0, 0, small.width, small.height);
      return small;
    } catch (e) { return null; }
  }

  function choose(file) {
    const mine = ++ticket;
    Object.assign(pic, { name: file.name || 'picture', size: file.size || 0, image: '', bytes: '', problem: '', busy: true, thumb: null });
    share();
    if (file.size > MAX_BYTES) { Object.assign(pic, { busy: false, problem: `This file is ${L.fileSize(file.size)}. The limit is ${L.fileSize(MAX_BYTES)}.` }); share(); return; }
    const bytes = new Promise((ok, no) => { const r = new FileReader(); r.onload = () => ok(new Uint8Array(r.result)); r.onerror = () => no(new L.InputError('This file could not be read. Try choosing it again.')); r.readAsArrayBuffer(file); });
    Promise.all([bytes.then(b => ({ b }), e => ({ e })), window.SmallEmbed.decodeImage(file).then(i => ({ i }), e => ({ e }))]).then(([b, i]) => {
      if (mine !== ticket) return;
      const why = e => (e && e.name === 'InputError' ? e.message : 'This picture could not be read. Try another file.');
      if (i.e && window.console && i.e.name !== 'InputError') console.error(i.e);
      Object.assign(pic, { busy: false, bytes: b.b || '', image: i.i || '', thumb: i.i ? thumbnail(i.i) : null, problem: i.e ? why(i.e) : b.e ? why(b.e) : '' });
      share();
    });
  }
  function forget() { ticket++; Object.assign(pic, { name: '', size: 0, image: '', bytes: '', problem: '', busy: false, thumb: null }); share(); }

  let nextId = 0;
  /** The box where the picture is chosen. kind: 'img' (photo tools) or 'file' (EXIF, which reads the file itself). */
  function pictureBox(kind) {
    const id = 'ds-pic' + (++nextId);
    const pick = el('input', { id, type: 'file', class: 'su-sr', tabindex: '-1', 'aria-hidden': 'true', 'aria-label': 'Your picture',
      accept: kind === 'file' ? 'image/jpeg,image/png,image/webp,image/tiff,.jpg,.jpeg,.png,.webp' : 'image/png,image/jpeg,image/webp,image/gif,image/bmp,image/svg+xml',
      onchange: () => { const f = pick.files && pick.files[0]; pick.value = ''; if (f) choose(f); } });
    const frame = el('div', { class: 'ds-thumb', 'aria-hidden': 'true' });
    const status = el('p', { class: 'su-help ds-picstatus', role: 'status' });
    const button = el('button', { type: 'button', class: 'su-btn su-go ds-choose', onclick: () => pick.click() });
    const none = el('button', { type: 'button', class: 'su-link', text: 'Use no picture', onclick: forget });
    const node = el('section', { class: 'su-card ds-picture', 'aria-label': 'Your picture' }, [frame,
      el('div', { class: 'ds-picinfo' }, [el('h2', { text: 'Your picture' }), status, el('div', { class: 'ds-picbuttons' }, [button, none]), pick])]);
    const box = { node, draw() {
      frame.textContent = '';
      if (pic.thumb) { const c = document.createElement('canvas'); c.width = pic.thumb.width; c.height = pic.thumb.height; c.getContext('2d').drawImage(pic.thumb, 0, 0); frame.appendChild(c); }
      frame.hidden = !pic.thumb;
      const chosen = pic.name && !pic.busy, readable = kind === 'file' ? pic.bytes : pic.image;
      button.textContent = pic.name ? 'Choose another picture' : 'Choose a picture';
      none.hidden = !pic.name;
      status.className = 'ds-picstatus ' + (chosen && pic.problem && !readable ? 'su-problem' : 'su-help');
      status.textContent = pic.busy ? `Reading ${pic.name}…`
        : !pic.name ? 'Choose it once: every photo tool here uses it. It stays on this page; it is not uploaded or kept.'
          : !readable ? pic.problem
            : [pic.name, pic.image ? `${L.fmt(pic.image.width, 0)} × ${L.fmt(pic.image.height, 0)} pixels` : '', L.fileSize(pic.size)].filter(Boolean).join(' · ') +
              (kind === 'file' && pic.problem ? '. It cannot be shown here, but its details can still be read.' : '. Every photo tool here uses it until you choose another.');
    } };
    box.draw();
    return box;
  }

  // ---------- a tab: its app as on its own page ----------
  const MEDIA = ['image', 'file', 'draw', 'audio', 'video', 'record'];
  /** Values from a link (an answer in the search box) become the app's settings here before it is shown. */
  function preset(slug, params) {
    const key = KEY + slug, inputs = app(slug).spec.inputs.filter(i => L.hasOwn(params, i.id) && !MEDIA.includes(i.type));
    if (!inputs.length) return false;
    let saved = {}; try { const s = JSON.parse(localStorage.getItem(key) || '{}'); if (s && typeof s === 'object' && !Array.isArray(s)) saved = s; } catch (e) { /* damaged: start again */ }
    inputs.forEach(i => { saved[i.id] = i.type === 'checkbox' ? params[i.id] === 'true' : String(params[i.id]).slice(0, 2000); });
    try { localStorage.setItem(key, JSON.stringify(saved)); } catch (e) { /* private mode: the values are lost */ }
    return true;
  }

  function page(t, x) {
    const path = t.id + '/' + x.id, parts = [];
    const nav = t.tabs.length > 1 ? el('nav', { class: 'su-tabs', 'aria-label': t.name }, t.tabs.map(y => el('a', { href: '#/' + t.id + '/' + y.id, 'aria-current': y === x ? 'page' : null, text: y.name }))) : null;
    const box = x.picture ? pictureBox(x.picture) : null;
    const node = el('div', { class: 'ds-tool' }, [nav, x.about ? el('p', { class: 'su-about ds-about', text: x.about }) : null, box ? box.node : null]);
    x.parts.forEach((part, n) => {
      const hid = `ds-${t.id}-${x.id}-${n}`, mount = el('div', { class: 'ds-mount' });
      node.appendChild(el('section', { class: 'ds-app', 'aria-labelledby': hid }, [
        el('div', { class: 'ds-apphead' }, [el('h2', { id: hid, text: part.name }), el('a', { class: 'su-link', href: `../../apps/${part.app}/index.html`, text: 'Open on its own page' })]), mount]));
      const handle = window.SmallEmbed.mount(app(part.app), mount, { key: KEY + part.app, prefix: `${t.id}-${x.id}-${n}-`, embedded: true, given: x.picture ? { [x.picture]: givenFor(x.picture) } : undefined });
      parts.push({ handle, picture: x.picture });
    });
    return { node, box, parts };
  }

  function screen(t) {
    return (ctx, params, sub) => {
      const x = t.tabs.find(y => y.id === sub) || t.tabs[0], path = t.id + '/' + x.id;
      // A link with values opens the tab afresh with them; otherwise the page made before comes back as it was.
      if (x.parts.map(p => preset(p.app, params || {})).some(Boolean)) views.delete(path);
      if (!views.has(path)) views.set(path, page(t, x));
      const v = views.get(path);
      refresh(v);
      return v.node;
    };
  }

  /** The first page: the picture box, so it can be chosen before a tool. */
  function top() {
    if (!homeBox) homeBox = pictureBox('img');
    return homeBox.node;
  }

  // 24 × 24 line drawings for this suite's tools.
  const ICONS = {
    brush: 'M14.5 4.5l5 5L11 18l-5-5zM6 13l-2.5 2.5C3 16 3 18 4 20c2 1 4 1 4.5.5L11 18', resize: 'M4 9V4h5M20 15v5h-5M4 4l6.5 6.5M20 20l-6.5-6.5M14 4h6v6M10 20H4v-6',
    crop: 'M7 3v14h14M3 7h14v14', caption: 'M4 5h16v14H4zM8 15h8M9.5 9h5M12 9v6', grid: 'M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z',
    info: 'M12 20.5a8.5 8.5 0 1 0 0-17 8.5 8.5 0 0 0 0 17zM12 11v5.5M12 7.5h.01',
    palette: 'M12 3.5a8.5 8.5 0 0 0 0 17c1.2 0 1.8-.8 1.8-1.7 0-1.3-1.2-1.6-1.2-2.8 0-1 .8-1.7 1.8-1.7h2.3a3.8 3.8 0 0 0 3.8-3.8C20.5 6.6 16.7 3.5 12 3.5zM7.5 11.5h.01M9.5 7.5h.01M14.5 7.5h.01',
    image: 'M4 5h16v14H4zM4 16l4.5-4.5 3.5 3.5 2.5-2.5L20 18M15.5 9.5h.01', code: 'M8.5 7 3.5 12l5 5M15.5 7l5 5-5 5M13.5 4.5l-3 15',
    mic: 'M12 3.5a2.8 2.8 0 0 0-2.8 2.8v5.4a2.8 2.8 0 0 0 5.6 0V6.3A2.8 2.8 0 0 0 12 3.5zM6.5 11.5a5.5 5.5 0 0 0 11 0M12 17v3.5M8.5 20.5h7', video: 'M3.5 7h12v10h-12zM15.5 10.5l5-3v9l-5-3'
  };

  const short = { resize: 'Resize', crop: 'Crop', colour: 'Colours', draw: 'Draw' };
  T.tools.forEach(t => { if (short[t.id]) t.short = short[t.id]; });
  const screens = {}; T.tools.forEach(t => { screens[t.screen] = screen(t); });
  window.Suite = start({ meta: T.meta, tools: T.tools, groups: T.GROUPS, examples: T.EXAMPLES, answer: window.SuiteAnswer.answer, screens, top, icons: ICONS, bar: ['resize', 'crop', 'colour', 'draw'],
    hint: 'Type #777 on white, instagram story size, or a tool', none: 'Nothing found. Try #777 on white, 1920x1080, youtube thumbnail size, or a word like crop or gif.' });
  window.Suite.picture = { choose, forget, state: () => pic }; // for the page's own tests
})();
