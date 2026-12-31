# Study Desk

One page that merges 30 of the Education & Study web apps into 11 tools.

- **Search box with answers:** `935/1100`, `attendance 26/40`, `3.2 cgpa to percentage`, `85% to cgpa`, `table of 7`, `is 97 prime`, `x^2 - 3x + 2 = 0`, `sin 30`, `mean 2 4 4 5`, `10C3`, `molar mass H2SO4`, `balance Fe + O2 -> Fe2O3`, `round 3.14159 to 3 sig figs`, `0.000045 in scientific notation`, `today in hijri`, `1 ramadan 1448`, `element fe`, or the name of a tool.
- **Typed once:** your CGPA scale (out of 4, 5 or 10) is used by the CGPA and the CGPA to percentage tools; the tables you are learning by the printed table and the timed quiz. A class's marks, typed once, are curved and summed up (mean, median, spread) side by side.
- **Your figures on the first page:** your next exam, the flashcards due today, your CGPA and your attendance, once you have entered your own.
- Marks, GPA and CGPA; times tables and sum worksheets; quadratic, matrix, unit circle and prime solvers; statistics and probability; the periodic table, molar mass and balancing equations; physics formulas, significant figures and scientific notation; flashcards, quizzes, vocabulary, spelling and typing; an exam planner and a weekly timetable; Hijri dates and inheritance shares.

Everything is worked out on your device and works offline. What you enter is kept in this browser only; *My data* on the first page saves a copy as a file.

## Tools and the apps they merge

| Tool | Tabs: apps |
|---|---|
| Marks & attendance | Marks %: `marks-percentage-calculator` · Attendance: `attendance-percentage-calculator` · Class results: `grade-curve-calculator`, `statistics-calculator` |
| GPA & CGPA | Semester GPA: `gpa-calculator` · CGPA: `cgpa-calculator` · CGPA ↔ percentage: `percentage-to-cgpa-converter` |
| Tables & practice sums | Times tables: `multiplication-table-generator` · Tables quiz: `times-table-quiz` · Sum worksheets: `math-practice-generator` |
| Maths solvers | Quadratic: `quadratic-equation-solver` · Matrices: `matrix-calculator` · Unit circle: `unit-circle-reference` · Primes & factors: `prime-number-checker` |
| Statistics & probability | Statistics: `statistics-calculator` · Probability: `probability-calculator` |
| Chemistry | Periodic table: `periodic-table` · Molar mass: `molar-mass-calculator` · Balance an equation: `equation-balancer-chemistry` |
| Physics & measurement | Physics formulas: `physics-formula-solver` · Significant figures: `significant-figures-calculator` · Scientific notation: `scientific-notation-converter` |
| Flashcards & quizzes | Flashcards: `flashcards` · Quiz maker: `quiz-maker` · Vocabulary: `vocabulary-builder` |
| Spelling & typing | Spelling test: `spelling-practice` · Typing lessons: `typing-tutor` |
| Exam & study planner | Exam countdown: `exam-countdown-planner` · Timetable: `study-timetable-maker` |
| Islamic studies | Hijri dates: `hijri-date-converter` · Inheritance shares: `islamic-inheritance-calculator` |

Every option of every app is on its page; nothing is fixed or hidden (a test checks this), and with the same values each tool gives the same result as its single app (a test checks this too). Every app fits, so none is left out. Two work a little differently from their single page:

- **Typing lessons:** as in the [single app](../../apps/typing-tutor/), the clock starts at the first key typed into an empty box. The page works the result out a moment after a key, so the first key is handed to the tutor on its own to start the clock; pasted text is still not timed. The speed is worked out again at each key.
- **Tables quiz:** the clock ticks every second while the quiz runs, as on the [single app](../../apps/times-table-quiz/), by working the answers out again (`screens.js`); it stops when you leave the quiz.

## How it is built

The sums are not copied: every tool calls the tested `compute` of the single apps in `web/apps/`.

| File | Holds |
|---|---|
| `tools.js` | Which tools there are, which apps each one merges, and `PROFILE`: what a person types once |
| `answer.js` | Answers for the search box |
| `screens.js` | Your figures on the first page, and the tick of the tables quiz |
| `../../shared/suite-core.js`, `suite.js`, `suite.css` | Shared by all suites |
| `index.html` | Made by `npm run gen` in `web/`; do not edit it |

## Test

```bash
cd web && node --test "suites/**/*.test.js"
```
