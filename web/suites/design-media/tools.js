// Which tools the Design Studio has and which existing apps each one merges.
// Each tab shows one app, drawn by the shared runtime (shared/runtime.js) with all its own options; screens.js puts them
// together. A tab with `picture` uses the one picture chosen for the whole suite instead of a picker of its own:
// picture: 'img' hands the app the decoded picture, picture: 'file' hands it the picture's file (its bytes, for EXIF).
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(slug => require('../../apps/' + slug + '/logic.js'));
  else root.SuiteTools = factory(slug => root.SmallApps[slug]);
})(typeof self !== 'undefined' ? self : this, function (app) {
  'use strict';
  const meta = { id: 'design-media', name: 'Design Studio', icon: 'brush', tagline: 'Pictures, colours, drawing, sound and video in one place',
    description: 'Resize, compress, crop and convert photos, memes, watermarks, collages, EXIF, colours and contrast, CSS buttons, icons, drawing, pixel art, ASCII art, voice and screen recording, audio trimming and video to GIF. Works offline; nothing leaves your device.',
    others: [{ name: 'Business Desk', href: '../business/index.html' }, { name: 'Calculator & Converter', href: '../calculator-converter/index.html' }, { name: 'Developer & Security Toolbox', href: '../dev-security/index.html' }, { name: 'Family Organiser', href: '../family/index.html' }, { name: 'Health Planner', href: '../health/index.html' }, { name: 'Money Planner', href: '../money/index.html' }, { name: 'Planner & Travel', href: '../planner-travel/index.html' }, { name: 'Study Desk', href: '../study/index.html' }, { name: 'Writing Desk', href: '../text-writing/index.html' }],
    media: true, styles: ['studio.css'], scripts: ['../../shared/runtime.js', 'tools.js', 'answer.js', 'screens.js'] };

  /** A tab: one app. more: { picture: 'img' | 'file', about: a line above it }. */
  const tab = (id, name, words, slug, more) => Object.assign({ id, name, words, parts: [{ app: slug, name: app(slug).meta.name }] }, more || {});
  const PIC = { picture: 'img' };

  const tools = [
    { id: 'resize', name: 'Resize & convert', icon: 'resize', group: 'Photos', blurb: 'Make a photo smaller, lighter or another file type', words: 'image photo picture size smaller file kb mb shrink', tabs: [
      tab('resize', 'Resize', 'resize scale width height pixels percentage enlarge whatsapp cnic', 'image-resizer', PIC),
      tab('compress', 'Compress', 'compress reduce file size kb mb smaller quality optimise optimize', 'image-compressor', PIC),
      tab('format', 'Change format', 'convert format png jpg jpeg webp gif bmp file type', 'image-format-converter', PIC),
      tab('svg', 'SVG to PNG', 'svg png vector logo rasterise rasterize', 'svg-to-png-converter')] },
    { id: 'crop', name: 'Crop & sizes', icon: 'crop', group: 'Photos', blurb: 'Crop to a shape, a round profile picture, social media sizes', words: 'crop cut trim square aspect ratio', tabs: [
      tab('crop', 'Crop', 'crop square 1:1 4:5 16:9 passport 35x45 a4 ratio zoom', 'image-cropper', PIC),
      tab('profile', 'Profile picture', 'profile picture avatar dp round circle whatsapp ring', 'profile-picture-cropper', PIC),
      tab('social', 'Social media sizes', 'instagram facebook whatsapp twitter x linkedin youtube tiktok pinterest post story cover banner size dimensions', 'social-media-image-sizes',
        { about: 'The sizes each platform asks for, and how your image fits. Type your image\'s size; no picture is needed.' })] },
    { id: 'words', name: 'Text on photos', icon: 'caption', group: 'Photos', blurb: 'Memes, watermarks and video thumbnails', words: 'text caption title writing on picture', tabs: [
      tab('meme', 'Meme', 'meme funny top bottom text impact caption', 'meme-generator', PIC),
      tab('watermark', 'Watermark', 'watermark copyright logo text protect shop name tiled', 'watermark-adder', PIC),
      tab('thumbnail', 'Thumbnail', 'thumbnail youtube video cover title badge 1280x720', 'thumbnail-maker', PIC)] },
    { id: 'layout', name: 'Collage & mockup', icon: 'grid', group: 'Photos', blurb: 'Several photos in one, or a screenshot in a phone or laptop', words: 'combine layout frame device', tabs: [
      tab('collage', 'Collage', 'collage grid combine photos together several pictures', 'photo-collage-maker', { about: 'A collage takes several photos, so it has its own boxes for them.' }),
      tab('mockup', 'Device frame', 'mockup frame phone tablet laptop browser screenshot device', 'mockup-frame-generator', PIC)] },
    { id: 'exif', name: 'Photo details', icon: 'info', group: 'Photos', blurb: 'See when and where a photo was taken, or remove it before sharing', words: 'exif metadata gps location camera privacy', tabs: [
      tab('view', 'See the details', 'exif viewer metadata camera date gps location map', 'exif-viewer', { picture: 'file' }),
      tab('remove', 'Remove the details', 'exif remover strip metadata gps location privacy clean', 'exif-remover', { picture: 'file' })] },

    { id: 'colour', name: 'Colours', icon: 'palette', group: 'Colour & web design', blurb: 'Palettes, contrast, colours from a picture, colour blindness', words: 'color colour hex rgb hsl', tabs: [
      tab('palette', 'Palette', 'palette scheme complementary analogous triadic shades css variables', 'color-palette-generator'),
      tab('contrast', 'Contrast', 'contrast wcag aa aaa accessibility readable text background', 'contrast-checker'),
      tab('pick', 'From a picture', 'colour picker eyedropper pixel main colours dominant photo logo', 'color-picker-from-image', PIC),
      tab('blind', 'Colour blindness', 'colour blindness color blind protanopia deuteranopia tritanopia simulate', 'color-blindness-simulator', PIC)] },
    { id: 'backgrounds', name: 'Backgrounds', icon: 'image', group: 'Colour & web design', blurb: 'Gradient wallpapers and placeholder images', words: 'wallpaper background blank', tabs: [
      tab('gradient', 'Gradient wallpaper', 'gradient wallpaper phone desktop background linear radial', 'gradient-wallpaper-maker'),
      tab('placeholder', 'Placeholder image', 'placeholder dummy image size text mockup', 'placeholder-image-generator')] },
    { id: 'css', name: 'Buttons, corners & fonts', icon: 'code', group: 'Colour & web design', blurb: 'CSS for a button, rounded corners, fonts that go together', words: 'css web website html design style', tabs: [
      tab('button', 'Button', 'css button generator hover padding shadow', 'css-button-generator'),
      tab('corners', 'Rounded corners', 'border radius rounded corners pill circle', 'border-radius-previewer'),
      tab('fonts', 'Font pairing', 'font pairing typeface heading body typography urdu nastaliq', 'font-pairing-preview')] },
    { id: 'icons', name: 'Icons & favicons', icon: 'star', group: 'Colour & web design', blurb: 'Find a free icon, or make a website icon from a logo', words: 'icon svg logo', tabs: [
      tab('find', 'Find an icon', 'icon search svg png open feather', 'icon-search-open-icons'),
      tab('favicon', 'Favicon', 'favicon website icon apple touch manifest ico browser tab', 'favicon-generator', PIC)] },

    { id: 'draw', name: 'Draw', icon: 'pen', group: 'Draw', blurb: 'A drawing pad, pixel art and your signature', words: 'draw paint sketch', tabs: [
      tab('pad', 'Drawing pad', 'drawing pad paint sketch doodle brush', 'drawing-pad'),
      tab('pixel', 'Pixel art', 'pixel art sprite 8 bit grid', 'pixel-art-editor'),
      tab('sign', 'Signature', 'signature sign autograph transparent png', 'signature-pad')] },
    { id: 'ascii', name: 'Text art', icon: 'hash', group: 'Draw', blurb: 'Big letters or a picture made of characters', words: 'ascii text art characters', tabs: [
      tab('letters', 'Big letters', 'ascii art banner big letters text', 'ascii-art-generator'),
      tab('picture', 'Picture to text', 'image to ascii photo characters', 'image-to-ascii', PIC)] },

    { id: 'audio', name: 'Audio', icon: 'mic', group: 'Sound & video', blurb: 'Record a voice note, or trim a song or recording', words: 'sound audio voice music', tabs: [
      tab('record', 'Record voice', 'audio recorder voice note microphone record wav', 'audio-recorder'),
      tab('trim', 'Trim audio', 'audio trimmer cut mp3 ringtone fade', 'audio-trimmer')] },
    { id: 'video', name: 'Video', icon: 'video', group: 'Sound & video', blurb: 'Record your screen, make a GIF, take pictures from a video', words: 'video clip movie', tabs: [
      tab('screen', 'Record the screen', 'screen recorder capture record screen tab window', 'screen-recorder-browser'),
      tab('gif', 'Video to GIF', 'video to gif animated gif clip', 'video-to-gif', { about: 'Video to GIF and Video frames each open their own video file.' }),
      tab('frames', 'Video frames', 'video frame grabber still picture screenshot from video', 'video-frame-grabber')] }
  ];
  tools.forEach(t => { t.screen = t.id; });
  const GROUPS = ['Photos', 'Colour & web design', 'Draw', 'Sound & video'];
  const EXAMPLES = ['#777 on white', 'instagram story size', '1920x1080', 'palette #1e88e5', 'rgb(30, 136, 229)', 'icon heart'];
  return { meta, tools, GROUPS, EXAMPLES };
});
