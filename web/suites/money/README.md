# Money Planner

One page that merges 46 of the single web apps into 12 tools.

- **Enter it once:** income, costs, what you have and what you owe are typed one time. The budget, safety fund, zakat, net worth and debt plan are all worked out from them, and so are the starting figures for buying a home and retirement.
- **Search box with answers:** `loan 10 lakh 12% 5 years`, `zakat on 10 lakh`, `tax on 2 lakh salary`, `save 5 lakh in 2 years`, `100 usd to pkr`, or the name of a tool.
- **Lakh and crore everywhere:** type `10 lakh` or `1.5 crore` in any amount box; long amounts are also shown in words.
- **At a glance:** the first page shows what is left each month, net worth, zakat and the month you will be free of debt.
- Loans, homes, savings goals, committee, wedding, retirement, investments, salary and tax, pricing, split costs and currency.

Everything is worked out on your device and works offline. What you enter is kept in this browser only.

## Figures that change

These are starting values, and each one can be edited on the page:

| Figure | Set to |
|---|---|
| Income tax slabs | Salaried persons, Pakistan, tax year 2027 (July 2026 to June 2027) |
| Gold and silver price | About the price in late December 2026 |
| Currency rates | Examples. Type today's rate |

## How it is built

The sums are not copied: every tool calls the tested `compute` of the single apps in `web/apps/`. The one sum of its own is "What is left" (`leftOver` in `tools.js`).

| File | Holds |
|---|---|
| `tools.js` | Which tools there are, which apps each one merges, and `PROFILE`: what a person enters once |
| `answer.js` | Answers for the search box |
| `screens.js` | The summary on the first page |
| `../../shared/suite-core.js`, `suite-math.js`, `suite-chart.js`, `suite-timer.js`, `suite.js`, `suite.css` | Shared by all suites |
| `index.html` | Made by `npm run gen` in `web/`; do not edit it |

The apps for discounts, sales tax, tips and trip fuel are in the [Calculator & Converter](../calculator-converter/) suite; the search box links to them.

## Test

```bash
cd web && node --test "suites/**/*.test.js"
```
