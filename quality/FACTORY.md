# How new apps are made (the factory loop)

Every batch of apps goes through the same loop before it can merge.

1. **Pick ideas.** Take the next useful ideas from `catalog/ideas.json` (status `planned`). Skip anything that is filler or duplicates an app we already have.
2. **Build.** Write the app on the platform's shared framework (web, windows or android), with a README.
3. **Test.** At least 3 test cases and 5 assertions, including a test that proves bad input is refused with a friendly message. Expected values are worked out by hand, not copied from the code's output.
4. **Review.** A reviewer scores the app in `quality/reviews/<platform>.json` on four marks out of 10: useful, complete, correct, edges. The note names the example that was checked by hand.
5. **Fix.** Anything the review finds is fixed, and a test is added for it.
6. **Rescore.** Run `python quality/score.py`. An app passes at 70/100 with no review mark below 5. Weak apps are rebuilt or dropped back to `planned`.
7. **Re-audit.** Each round also re-reviews a sample of older apps, so quality does not drift.
8. **Pull request.** CI runs every platform's tests and `python quality/score.py --check`, which fails if any built app is below the bar or if `QUALITY.md` is out of date.

Scores are shown in `QUALITY.md` and on the showcase page.
