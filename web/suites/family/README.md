# Family Organiser

One page that merges 25 of the single web apps (all of the Home & Family apps) into 11 tools.

| Tool | Tabs | Apps it merges |
|---|---|---|
| Family spending | Expenses, School fees, Tutors | family-expense-tracker, school-fee-planner, tuition-fee-tracker |
| Children | Reward chart, Baby names | kids-reward-chart, baby-name-finder |
| Family tree & emergency card | Family tree, Emergency card | family-tree-builder, emergency-contacts-card |
| Events & guests | Plan an event | event-planner, guest-list-manager |
| Birthdays & gifts | Birthdays, Gift ideas, Secret gift draw | birthday-reminder-list, gift-ideas-tracker, secret-gift-exchange |
| Electricity, gas & water | Meter readings, Load planner, Water use | utility-meter-log, electricity-load-planner, water-usage-calculator |
| Rent | Tenants, Rent receipt | tenant-rent-tracker, rent-receipt-generator |
| Car & repairs | Car service, Repairs log | car-service-reminder, maintenance-log |
| Pets & plants | Pets, Plants | pet-care-tracker, plant-watering-schedule |
| Belongings & moving | Valuables, Moving house | home-inventory, moving-checklist |
| Cooking & laundry | Recipes, Laundry symbols | recipe-box, laundry-symbol-guide |

- **Type it once:** one guest list (with the event's name and date) feeds both the event plan and the headcount, food and tables. The car's odometer typed in Car service also starts the Repairs log.
- **Search box with answers:** `girl names meaning light`, `iron 2 dots`, `birthday 25/12/1990`, `secret santa Ali, Sara, Bilal`, `rent receipt 45000`, `3000 watts in amps`, `recipe karahi`, or the name of a tool.
- **What is coming up:** the first page shows the next birthday, the next event, what was spent and what the car needs next.
- **A copy of the data:** save every list as a file and bring it back, on this device or another.

Every option of every app is still there: nothing is fixed or hidden, and the choices are the apps' own. Every app fits, so none is left out.
Everything is worked out on your device and works offline. What you enter is kept in this browser only.

## How it is built

The sums are not copied: every tool calls the tested `compute` of the single apps in `web/apps/`.

| File | Holds |
|---|---|
| `tools.js` | Which tools there are, which apps each one merges, and `PROFILE`: what is typed once |
| `answer.js` | Answers for the search box |
| `screens.js` | The summary on the first page |
| `../../shared/suite-core.js`, `suite-chart.js`, `suite.js`, `suite.css` | Shared by all suites |
| `index.html` | Made by `npm run gen` in `web/`; do not edit it |

## Test

```bash
cd web && node --test "suites/**/*.test.js"
```
