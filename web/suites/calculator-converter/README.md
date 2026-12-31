# Calculator & Converter

One page that merges 65 of the single web apps into 15 tools.

- **Search box with answers:** `5 ft 8 in to cm`, `10 marla in sq ft`, `2500 + 10%`, `20% off 5000`, `100 f to c`, or the name of a tool.
- **Convert units:** 14 quantities on one screen, with marla, kanal, tola and maund, and every unit at once.
- **Room planner:** measure a room once for its paint, floor tiles, AC size, bricks and concrete.
- **Power & gas bills:** one list of appliances for the monthly bill, UPS backup time and solar size.
- Calculator with history, percent and prices, dates and time, kitchen, sizes, travel, maths, shapes, electrical and screens.

Everything is worked out on your device and works offline. Favourites, history and what you typed are kept in this browser only.

## How it is built

The sums are not copied: every tool calls the tested `compute` of the single apps in `web/apps/`.

| File | Holds |
|---|---|
| `tools.js` | Which tools there are, which apps each one merges, and which inputs they share |
| `units.js` | The one converter, and the reader for typed amounts |
| `answer.js` | Answers for the search box and the calculator |
| `screens.js` | The calculator and converter screens |
| `../../shared/suite-core.js`, `suite-math.js`, `suite-chart.js`, `suite-timer.js`, `suite.js`, `suite.css` | Shared by all suites |
| `index.html` | Made by `npm run gen` in `web/`; do not edit it |

To make another suite, add `web/suites/<id>/tools.js` with its own `meta.scripts`, then run `npm run gen`.

## Test

```bash
cd web && node --test "suites/**/*.test.js"
```
