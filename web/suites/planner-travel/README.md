# Planner & Travel

One page that merges 50 of the single web apps into 13 tools.

| Tool | Tabs (and the apps they merge) |
|---|---|
| To-do lists | To-do list (to-do-list), Board (kanban-board), Urgent or important (eisenhower-matrix), Repeating jobs (recurring-task-planner) |
| My day | Day plan (daily-planner), Calendar (simple-calendar), Dates ahead (add-days-to-date, week-number-finder), Sleep times (sleep-calculator) |
| Timers | Pomodoro (pomodoro-timer), Stopwatch (stopwatch-with-laps), Countdown (countdown-timer), Focus sounds (focus-sound-generator) |
| World time | World clock (world-clock), Meeting time (time-zone-meeting-planner), Flight & jet lag (flight-time-calculator, jet-lag-planner) |
| Notes & journal | Notes (notes-pad), Journal (daily-journal), Gratitude (gratitude-journal) |
| Checklists & links | Checklist (checklist-maker), Bookmarks (bookmark-organizer, password-free-quick-links) |
| Habits & goals | Habits (habit-tracker), Goals (goal-planner-okr), Reading list (reading-list-tracker), Weekly review (weekly-review-template) |
| Decide | Score options (decision-matrix), Pros and cons (pros-and-cons-list) |
| Work hours | Time tracker (time-tracker), Timesheet (timesheet-calculator), Shift rota (shift-schedule-planner), Meeting cost (meeting-cost-calculator) |
| Home & family | Grocery list (grocery-list), Meal plan (meal-planner), Chore chart (chore-chart), Guests (event-rsvp-counter) |
| Trip planner | Itinerary (travel-itinerary-builder), Budget (trip-budget-planner), Hotels (hotel-cost-comparator), Leave & holidays (holiday-planner), Distance (distance-calculator) |
| Before you go | Packing list (packing-list-generator), Bag weight (travel-packing-weight), Visa papers (visa-document-checklist), Hajj & Umrah (hajj-and-umrah-checklist), Phrasebook (travel-phrasebook) |
| Travel money | Expenses (trip-expense-log), Cash to carry (currency-cash-planner), Fuel split (road-trip-fuel-splitter) |

- **Type the trip once:** its first day, length and travellers. The itinerary, budget and packing list use them, and the hotel dates, visa dates and the countdown start from them.
- **Shared boxes:** one date gives the days ahead and its week number; one flight (from, to, date) gives the flight times and the jet lag plan; one list of links makes both the bookmarks file and a start page (the first tag is its group).
- **Search box with answers:** `time in dubai`, `90 days from today`, `45 working days from 2027-01-04`, `week 12 2027`, `wake up at 6:30`, `days until 2027-06-10`, `thank you in arabic`, `fuel 600 km 12 km/l`, `packing for beach 5 days`, or the name of a tool.
- **Clocks that tick:** the world clock, countdown, stopwatch, day plan and a meeting's running cost update by themselves on their page. The pomodoro and focus sounds have one Start button and go on while other pages are open.

Every option of every app is still there: under Options on its card, or in a shared box at the top of the tab. The Start box of the pomodoro and of the focus sound is their Start button. No app had to be left out.

Everything is worked out on your device and works offline. What you enter is kept in this browser only; save a copy from the first page.

## Limits

- The stopwatch takes a lap when the page redraws after the box is ticked, which can be up to a tenth of a second late. Its single app (`web/apps/stopwatch-with-laps/`) notes the exact moment of the click.
- The jet lag plan knows fewer cities than the flight calculator; for the others it says so and asks for a city in the same time zone.

## How it is built

The sums are not copied: every tool calls the tested `compute` of the single apps in `web/apps/`.

| File | Holds |
|---|---|
| `tools.js` | Which tools there are, which apps each one merges, and `PROFILE`: the trip, typed once |
| `answer.js` | Answers for the search box |
| `screens.js` | The glance at today and the next trip on the first page |
| `../../shared/suite-core.js`, `suite-chart.js`, `suite-timer.js`, `suite.js`, `suite.css` | Shared by all suites |
| `index.html` | Made by `npm run gen` in `web/`; do not edit it |

## Test

```bash
cd web && node --test "suites/planner-travel/*.test.js"
```
