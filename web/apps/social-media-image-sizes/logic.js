(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('../../shared/lib.js'));
  else root.SmallApp = factory(root.SmallLib);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const meta = {
    slug: 'social-media-image-sizes', name: 'Social Media Image Sizes', tagline: 'Recommended sizes per platform',
    features: ['Commonly recommended image sizes for Instagram, Facebook, WhatsApp, X, LinkedIn, YouTube, TikTok, Pinterest and website link previews',
      'Width, height and aspect ratio for each, with notes on cropping and safe areas', 'Fit your own photo: how much to crop to fill the space, or the bars added to fit it whole',
      'Warns when your image is smaller than the recommended size and would look blurry']
  };

  // [id, platform, use, width, height, note]. Commonly recommended sizes; platforms change these, so check their help pages.
  const SIZES = [
    ['ig-square', 'Instagram', 'Square post', 1080, 1080, ''],
    ['ig-portrait', 'Instagram', 'Portrait post (4:5)', 1080, 1350, 'Takes the most space in the feed.'],
    ['ig-grid', 'Instagram', 'Portrait post (3:4, profile grid shape)', 1080, 1440, 'The profile grid shows posts in 3:4.'],
    ['ig-landscape', 'Instagram', 'Landscape post', 1080, 566, ''],
    ['ig-story', 'Instagram', 'Story or Reel', 1080, 1920, 'Keep text away from the top and bottom ~250 px, where buttons sit.'],
    ['ig-profile', 'Instagram', 'Profile photo', 320, 320, 'Shown as a small circle.'],
    ['fb-post', 'Facebook', 'Feed photo', 1080, 1350, 'Square 1080 × 1080 also works.'],
    ['fb-link', 'Facebook', 'Shared link image', 1200, 630, 'Same as the website link preview size.'],
    ['fb-cover', 'Facebook', 'Page cover photo', 820, 312, 'Phones show a 640 × 360 crop: keep key content in the middle.'],
    ['fb-story', 'Facebook', 'Story', 1080, 1920, ''],
    ['fb-profile', 'Facebook', 'Profile picture', 320, 320, 'Shown as a circle.'],
    ['wa-status', 'WhatsApp', 'Status', 1080, 1920, 'Full-screen 9:16.'],
    ['x-post', 'X (Twitter)', 'Post image', 1600, 900, '16:9 shows uncropped in the timeline.'],
    ['x-header', 'X (Twitter)', 'Header', 1500, 500, 'The profile photo covers part of the bottom left.'],
    ['x-profile', 'X (Twitter)', 'Profile photo', 400, 400, 'Shown as a circle.'],
    ['li-post', 'LinkedIn', 'Shared image', 1200, 627, ''],
    ['li-banner', 'LinkedIn', 'Personal background banner', 1584, 396, ''],
    ['li-company', 'LinkedIn', 'Company page cover', 1128, 191, ''],
    ['li-profile', 'LinkedIn', 'Profile photo', 400, 400, ''],
    ['yt-thumb', 'YouTube', 'Video thumbnail', 1280, 720, 'At least 640 wide; under 2 MB.'],
    ['yt-banner', 'YouTube', 'Channel banner', 2560, 1440, 'Only the middle 1546 × 423 shows on every device.'],
    ['yt-profile', 'YouTube', 'Profile picture', 800, 800, 'Shown as a circle.'],
    ['tt-video', 'TikTok', 'Video or photo post', 1080, 1920, 'Keep captions clear of the right-hand buttons.'],
    ['pin-standard', 'Pinterest', 'Standard pin', 1000, 1500, '2:3 is the recommended shape.'],
    ['web-og', 'Website', 'Link preview (Open Graph image)', 1200, 630, 'Used by WhatsApp, Facebook, LinkedIn and others when a link is shared.']
  ];
  const PLATFORMS = ['All platforms'].concat([...new Set(SIZES.map(s => s[1]))]);
  const BY_ID = Object.fromEntries(SIZES.map(s => [s[0], s]));

  function gcd(a, b) { return b ? gcd(b, a % b) : a; }
  /** "4:5" when the simplest whole ratio is small, otherwise "1.91:1". */
  function ratioText(w, h) {
    const g = gcd(w, h), a = w / g, b = h / g;
    if (a <= 32 && b <= 32) return `${a}:${b}`;
    return w >= h ? `${L.fmtSmart(L.round(w / h, 2), 2)}:1` : `1:${L.fmtSmart(L.round(h / w, 2), 2)}`;
  }

  /** How an image of W × H goes into a T × U space by filling (crop) or fitting (bars). */
  function fitImage(W, H, T, U, mode) {
    if (mode === 'fill') {
      const s = Math.max(T / W, U / H);
      const keepW = Math.min(W, T / s), keepH = Math.min(H, U / s);
      return { scale: s, scaledW: W * s, scaledH: H * s, cropW: W - keepW, cropH: H - keepH, keepW, keepH };
    }
    const s = Math.min(T / W, U / H);
    return { scale: s, scaledW: W * s, scaledH: H * s, barW: T - W * s, barH: U - H * s };
  }

  const spec = {
    inputs: [
      { id: 'platform', label: 'Platform', type: 'select', value: 'All platforms', options: PLATFORMS },
      { id: 'target', label: 'Fit my image to', type: 'select', value: 'ig-portrait', options: SIZES.map(s => ({ value: s[0], label: `${s[1]}: ${s[2]} (${s[3]} × ${s[4]})` })) },
      { id: 'w', label: 'My image width (px)', type: 'number', value: '4000' },
      { id: 'h', label: 'My image height (px)', type: 'number', value: '3000' },
      { id: 'mode', label: 'How to fit it', type: 'select', value: 'fill', options: [{ value: 'fill', label: 'Fill the space (crop the edges)' }, { value: 'fit', label: 'Show it whole (add bars)' }] }
    ],
    compute(v) {
      const platform = v.platform === undefined || v.platform === '' ? 'All platforms' : v.platform;
      if (!PLATFORMS.includes(platform)) L.fail('Choose a valid platform.');
      const t = L.choice(BY_ID, v.target, 'size to fit to');
      const mode = v.mode === undefined || v.mode === '' ? 'fill' : v.mode;
      L.choice({ fill: 1, fit: 1 }, mode, 'fit option');
      const W = L.num(v.w, 'My image width', { integer: true, min: 1, max: 100000 });
      const H = L.num(v.h, 'My image height', { integer: true, min: 1, max: 100000 });
      const [, plat, use, T, U] = t;
      const f = fitImage(W, H, T, U, mode);
      const px = x => L.fmt(Math.round(x), 0);
      const items = [
        { label: `${plat}: ${use}`, value: `${T} × ${U} px (${ratioText(T, U)})`, highlight: true },
        { label: 'Your image', value: `${px(W)} × ${px(H)} px (${ratioText(W, H)})` }
      ];
      const same = Math.abs(W / H - T / U) < 0.005;
      if (same) items.push({ label: 'Shape', value: 'already the right shape: just resize, nothing is cut off' });
      else if (mode === 'fill') {
        const side = f.cropW > 0.5 ? `${px(f.cropW)} px of width (${px(f.cropW / 2)} px from each side)` : `${px(f.cropH)} px of height (${px(f.cropH / 2)} px from top and bottom)`;
        items.push({ label: 'Crop from your image', value: `${side}, keeping ${px(f.keepW)} × ${px(f.keepH)} px` });
        items.push({ label: 'Lost to the crop', value: `${L.fmt((1 - (f.keepW * f.keepH) / (W * H)) * 100, 1)}% of the picture` });
      } else {
        items.push({ label: 'Resized to', value: `${px(f.scaledW)} × ${px(f.scaledH)} px` });
        items.push({ label: 'Bars added', value: f.barW > 0.5 ? `${px(f.barW)} px of width (${px(f.barW / 2)} px each side)` : `${px(f.barH)} px of height (${px(f.barH / 2)} px top and bottom)` });
      }
      items.push({ label: 'Scaling', value: f.scale > 1.001 ? `enlarged ${L.fmt(f.scale, 2)}× — your image is smaller than recommended and may look blurry` : `shrunk to ${L.fmt(f.scale * 100, 1)}% (fine: platforms prefer at least this size)` });
      const rows = SIZES.filter(s => platform === 'All platforms' || s[1] === platform).map(s => [s[1], s[2], `${s[3]} × ${s[4]}`, ratioText(s[3], s[4]), s[5]]);
      return {
        items,
        table: { caption: `Recommended sizes: ${platform}`, columns: ['Platform', 'Use', 'Size (px)', 'Shape', 'Notes'], rows },
        note: 'Commonly recommended sizes, collected as a guide: platforms change their layouts, so check the platform\'s own help page before an important campaign. ' + (t[5] ? t[5] + ' ' : '') +
          'Uploading bigger than this in the same shape is fine; the platform will shrink it.'
      };
    }
  };
  return { meta, spec, fitImage, ratioText, SIZES };
});
