# Health Planner

One page that merges 35 of the single web apps into 12 tools.

- **Enter it once:** sex, age, height and weight are typed one time. Healthy weight, body fat, calories, protein, water, steps, calories burned and pulse zones all use them.
- **Search box with answers:** `bmi 72 kg 5'8`, `10000 steps`, `cricket 1 hour`, `2 paratha`, `bp 135/88`, `10 km in 55 min`, or the name of a tool.
- **Heights as people say them:** `172`, `5'8`, `5.8` or `5 ft 8 in`. Waist, neck and hips in cm or inches.
- **Records that grow:** blood pressure, sugar, food, symptoms, mood, periods and a baby log. The newest entry is on top, with a chart and a table to copy for a doctor.
- **Timers:** intervals, stretching, breathing and desk breaks with one Start button. They go on while other pages of the suite are open.
- **A copy of the data:** save everything as a file and bring it back, on this device or another.

Everything is worked out on your device and works offline. What you enter is kept in this browser only.

## Limits

This suite works out figures and keeps records. It does not diagnose. Ranges are for adults, except in My child (birth to 5 years). The dose tool only does arithmetic with the numbers typed into it, and never starts with a weight.

| Figure | Source |
|---|---|
| Healthy weight | WHO limits, or the lower ones for South Asians (default) |
| Blood pressure | ACC/AHA 2017 (the 2025 guideline kept the same limits), or ESC/ESH 2018 |
| Blood sugar | ADA targets |
| Vaccines | Pakistan EPI: birth, 6, 10 and 14 weeks, 9 and 15 months |
| Child growth | WHO standards 2006 |

## How it is built

The sums are not copied: every tool calls the tested `compute` of the single apps in `web/apps/`.

| File | Holds |
|---|---|
| `tools.js` | Which tools there are, which apps each one merges, and `PROFILE`: what a person enters once |
| `answer.js` | Answers for the search box |
| `screens.js` | The summary on the first page |
| `../../shared/suite-core.js`, `suite-math.js`, `suite-chart.js`, `suite-timer.js`, `suite.js`, `suite.css` | Shared by all suites |
| `index.html` | Made by `npm run gen` in `web/`; do not edit it |

## Test

```bash
cd web && node --test "suites/**/*.test.js"
```
