# Design Studio

One page that merges the 35 Design & Media web apps into 13 tools: photos, colours, web design, drawing, sound and video.

- **Choose your picture once:** the box at the top of every photo tool (and on the first page) holds one picture. Resize, compress, convert, crop, profile picture, meme, watermark, thumbnail, device frame, favicon, colours from a picture, colour blindness, picture to text and both EXIF tools all use it. The EXIF tools read the picture's file itself, so even a photo the browser cannot show (a TIFF) can still be checked and cleaned. The picture stays on the page: it is not uploaded, and not kept after the page is closed.
- **Search box with answers:** `#777 on white` (contrast), `palette #1e88e5`, `#1e88e5` (rgb and hsl), `rgb(30, 136, 229)` (hex), `1920x1080` (aspect ratio), `instagram story size`, `youtube thumbnail size`, `placeholder 1200x628`, `icon heart`, `ascii hello`, or the name of a tool. An answer opens its tool with the values filled in.
- **Work goes on while you look elsewhere:** a recording, a drawing or a half-made GIF stays as it was when you open another tool and come back.
- Each tool keeps its own settings on this device, apart from the single app's page, so the two never overwrite each other.

Everything is worked out on your device and works offline.

## Tools and the apps they merge

| Tool | Tabs: apps |
|---|---|
| Resize & convert | Resize: `image-resizer` · Compress: `image-compressor` · Change format: `image-format-converter` · SVG to PNG: `svg-to-png-converter` |
| Crop & sizes | Crop: `image-cropper` · Profile picture: `profile-picture-cropper` · Social media sizes: `social-media-image-sizes` |
| Text on photos | Meme: `meme-generator` · Watermark: `watermark-adder` · Thumbnail: `thumbnail-maker` |
| Collage & mockup | Collage: `photo-collage-maker` · Device frame: `mockup-frame-generator` |
| Photo details | See the details: `exif-viewer` · Remove the details: `exif-remover` |
| Colours | Palette: `color-palette-generator` · Contrast: `contrast-checker` · From a picture: `color-picker-from-image` · Colour blindness: `color-blindness-simulator` |
| Backgrounds | Gradient wallpaper: `gradient-wallpaper-maker` · Placeholder image: `placeholder-image-generator` |
| Buttons, corners & fonts | Button: `css-button-generator` · Rounded corners: `border-radius-previewer` · Font pairing: `font-pairing-preview` |
| Icons & favicons | Find an icon: `icon-search-open-icons` · Favicon: `favicon-generator` |
| Draw | Drawing pad: `drawing-pad` · Pixel art: `pixel-art-editor` · Signature: `signature-pad` |
| Text art | Big letters: `ascii-art-generator` · Picture to text: `image-to-ascii` |
| Audio | Record voice: `audio-recorder` · Trim audio: `audio-trimmer` |
| Video | Record the screen: `screen-recorder-browser` · Video to GIF: `video-to-gif` · Video frames: `video-frame-grabber` |

Every app fits, so none is left out, and every option of every app is on its tab, as on its own page (a test checks each one). Each tab also links to the single app's page. Three things differ a little:

- **The picture:** a photo tool has no picture box of its own; it uses the one chosen at the top. *Use no picture* goes back to none (the favicon then uses its letters, the thumbnail its plain card).
- **Collage** takes several photos, so it keeps its own nine boxes.
- **Video to GIF and Video frames** each open their video file, as on their own pages: a video is read into the page that uses it, so one file cannot be handed from one to the other.

## How it is built

Nothing is copied: each tab shows the single app's own form and result with the shared runtime (`web/shared/runtime.js`), so the sums are the tested `compute` of the app in `web/apps/`, and every option is there.

| File | Holds |
|---|---|
| `tools.js` | Which tools there are, which apps each one merges, and which tabs use the picture |
| `answer.js` | Answers for the search box |
| `screens.js` | The tabs, the picture chosen once, and the icons of the tools |
| `studio.css` | The look of the apps' forms and results in the suite, light and dark |
| `../../shared/suite-core.js`, `suite.js`, `suite.css`, `runtime.js` | Shared by all suites and apps |
| `index.html` | Made by `npm run gen` in `web/`; do not edit it |

## Test

```bash
cd web && node --test "suites/design-media/*.test.js"
```
