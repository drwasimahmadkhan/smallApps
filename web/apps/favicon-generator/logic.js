(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'favicon-generator', name: 'Favicon Generator', tagline: 'Favicons in all sizes from one image',
    features: ['Makes every favicon a site needs from one logo: 16, 32 and 48 pixel icons, the 180 pixel Apple touch icon and the 192 and 512 pixel Android / web-app icons',
      'Packs the 16, 32 and 48 pixel icons into one favicon.ico file',
      'Crops a logo to a centred square, or fits the whole logo with padding on a transparent or coloured background',
      'No logo? Type one to three letters (any script) for a simple letter icon',
      'Gives the HTML <link> tags and the site.webmanifest to copy, matching the file names', 'Made in your browser; nothing is uploaded']
  };

  // The sizes current browsers and platforms ask for, with their usual file names.
  const SIZES = [
    { size: 16, file: 'favicon-16x16', use: 'Browser tab (standard screens)' },
    { size: 32, file: 'favicon-32x32', use: 'Browser tab (sharp screens), taskbar' },
    { size: 48, file: 'favicon-48x48', use: 'Windows site tiles; Google asks for a multiple of 48 in search results' },
    { size: 180, file: 'apple-touch-icon', use: 'iPhone and iPad home screen (always opaque)' },
    { size: 192, file: 'android-chrome-192x192', use: 'Android home screen, web app manifest' },
    { size: 512, file: 'android-chrome-512x512', use: 'Web app install and splash screen' }
  ];
  const SHAPES = { crop: 'Crop to a centred square', pad: 'Fit the whole image with padding' };
  const CODE = { html: 'HTML <link> tags', manifest: 'site.webmanifest file' };

  /** The size of a logo of sw × sh fitted inside a box of n with pad (0-0.3 of each side) around it. */
  function fitInside(n, sw, sh, pad) {
    const inner = Math.max(1, Math.round(n * (1 - 2 * pad)));
    const f = L.fitRatio(inner, inner, sw, sh);
    return { width: f.width, height: f.height, x: Math.floor((n - f.width) / 2), y: Math.floor((n - f.height) / 2) };
  }

  /** One square icon of n pixels from a source image (already a square for "crop"). */
  function iconFrom(src, n, shape, pad, bg) {
    if (shape === 'crop' && pad === 0 && bg[3] === 0) return L.imageResize(src, n, n);
    const canvas = L.imageNew(n, n, bg);
    const f = shape === 'crop' ? fitInside(n, 1, 1, pad) : fitInside(n, src.width, src.height, pad);
    return L.imageDraw(canvas, L.imageResize(src, f.width, f.height), f.x, f.y);
  }

  function htmlTags(theme) {
    return ['<link rel="icon" href="/favicon.ico" sizes="16x16 32x32 48x48">',
      '<link rel="icon" type="image/png" sizes="32x32" href="/favicon-32x32.png">',
      '<link rel="icon" type="image/png" sizes="16x16" href="/favicon-16x16.png">',
      '<link rel="apple-touch-icon" sizes="180x180" href="/apple-touch-icon.png">',
      '<link rel="manifest" href="/site.webmanifest">',
      `<meta name="theme-color" content="${theme}">`].join('\n');
  }

  function manifest(name, theme, bg) {
    return JSON.stringify({
      name, short_name: name.length > 12 ? name.slice(0, 12).trim() : name,
      icons: [{ src: '/android-chrome-192x192.png', sizes: '192x192', type: 'image/png' }, { src: '/android-chrome-512x512.png', sizes: '512x512', type: 'image/png' }],
      theme_color: theme, background_color: bg, display: 'standalone'
    }, null, 2);
  }

  const spec = {
    inputs: [
      { id: 'img', label: 'Logo or image', type: 'image', help: 'A square logo of 512 pixels or more works best. Read in this browser only.' },
      { id: 'letters', label: 'Or letters (when no image is chosen)', type: 'text', value: 'S', help: 'One to three letters, in any language.' },
      { id: 'shape', label: 'Shape', type: 'select', value: 'pad', options: Object.keys(SHAPES).map(k => ({ value: k, label: SHAPES[k] })) },
      { id: 'padding', label: 'Padding (% of each side, 0-30)', type: 'number', value: '8' },
      { id: 'background', label: 'Background colour', type: 'color', value: '#3554d1' },
      { id: 'transparent', label: 'Transparent background (except the Apple icon)', type: 'checkbox', value: false },
      { id: 'textColour', label: 'Letter colour', type: 'color', value: '#ffffff' },
      { id: 'name', label: 'Site name (for the manifest)', type: 'text', value: 'My Website' },
      { id: 'code', label: 'Code to copy', type: 'select', value: 'html', options: Object.keys(CODE).map(k => ({ value: k, label: CODE[k] })) }
    ],
    compute(v) {
      const img = L.imageInput(v.img, 'the logo');
      const shape = L.choice(SHAPES, v.shape, 'shape') && v.shape;
      const pad = L.num(v.padding, 'padding', { min: 0, max: 30 }) / 100;
      const bgRgb = L.parseHexColor(v.background, 'the background colour');
      const fg = L.toHex(L.parseHexColor(v.textColour, 'the letter colour'));
      const code = L.choice(CODE, v.code === undefined || v.code === '' ? 'html' : v.code, 'code type') && (v.code || 'html');
      const name = String(v.name || '').trim() || 'My Website';
      if (name.length > 60) L.fail('Keep the site name to 60 characters or fewer.');
      const theme = L.toHex(bgRgb);
      const clearBg = v.transparent ? [0, 0, 0, 0] : bgRgb.concat(255);
      let images;
      let source;
      if (img) {
        if (img.width < 16 || img.height < 16) L.fail(`The image is only ${img.width} × ${img.height} pixels. Use one at least 48 pixels wide, ideally 512.`);
        // Crop once to a square, shrink once to 512, then make the smaller icons from that.
        let src = img;
        if (shape === 'crop') { const c = L.coverCrop(img.width, img.height, 1, 1); src = L.imageCrop(img, c.x, c.y, c.width, c.height); }
        const big = Math.max(src.width, src.height);
        if (big > 512) { const s = 512 / big; src = L.imageResize(src, Math.max(1, Math.round(src.width * s)), Math.max(1, Math.round(src.height * s))); }
        images = SIZES.map(s => {
          const opaque = s.size === 180;
          let icon = iconFrom(src, s.size, shape, pad, opaque ? bgRgb.concat(255) : clearBg);
          if (opaque) icon = L.imageFlatten(icon, bgRgb);
          return { width: s.size, height: s.size, data: icon.data, format: 'image/png', filename: s.file, caption: s.file + '.png' };
        });
        source = `${img.name || 'image'}, ${L.fmt(img.width, 0)} × ${L.fmt(img.height, 0)} pixels`;
      } else {
        const letters = String(v.letters || '').trim();
        if (!letters) L.fail('Choose a logo image, or type one to three letters for a letter icon.');
        const chars = Array.from(letters);
        if (chars.length > 3) L.fail('Use one to three letters for a letter icon (a short word will not be readable at 16 pixels).');
        const scale = [0.62, 0.5, 0.38][chars.length - 1];
        images = SIZES.map(s => {
          const icon = L.imageNew(s.size, s.size, s.size === 180 ? bgRgb.concat(255) : clearBg);
          return { width: s.size, height: s.size, data: icon.data, format: 'image/png', filename: s.file, caption: s.file + '.png',
            labels: [{ text: letters, x: s.size / 2, y: s.size / 2 + s.size * 0.03, size: Math.max(6, Math.round(s.size * scale)), bold: true, color: fg, align: 'center', baseline: 'middle' }] };
        });
        source = `the letters “${letters}”`;
      }
      return {
        images,
        ico: { filename: 'favicon.ico', from: [0, 1, 2] },
        items: [
          { label: 'Files', value: 'favicon.ico + 6 PNG icons' },
          { label: 'Made from', value: source },
          { label: 'Shape', value: img ? SHAPES[shape] + (pad ? `, ${L.fmt(pad * 100, 0)}% padding` : '') : 'letters on a square' },
          { label: 'Background', value: v.transparent ? 'transparent (Apple icon on ' + theme + ')' : theme }
        ],
        table: { caption: 'Icon sizes', columns: ['File', 'Pixels', 'Used for'], rows: [['favicon.ico', '16, 32, 48', 'Older browsers and /favicon.ico requests']].concat(SIZES.map(s => [s.file + '.png', `${s.size} × ${s.size}`, s.use])) },
        text: code === 'html' ? htmlTags(theme) : manifest(name, theme, theme),
        filename: code === 'html' ? 'favicon-tags.html' : 'site.webmanifest',
        mime: code === 'html' ? 'text/html' : 'application/manifest+json',
        note: 'Put all the files in the top folder of your website, then paste the tags into the <head> of every page. Download each icon with its own button.'
      };
    }
  };
  return { meta, spec, SIZES, fitInside, iconFrom, htmlTags, manifest };
});
