# Review guide for smallApps

When reviewing a pull request, focus on what would hurt a real user:

1. **Wrong results.** Check formulas against a worked example (loan EMI, zakat nisab, tax, unit conversion). Off-by-one in dates, rounding of money (round only for display), division by zero.
2. **Data loss.** Any Windows tool that renames, moves or deletes files must preview first, confirm, avoid overwriting, and never delete permanently.
3. **Security.** No `innerHTML` with user input, no `eval`, no network requests, no secrets in code, no shell commands built from user input.
4. **Tests.** New logic must come with tests for edge cases and invalid input. Flag tests that only check the happy path or assert nothing.
5. **Catalog honesty.** An app listed as built must have working tests; generated files must not be edited by hand.
6. **Usability.** Clear labels with units, sensible defaults, error messages that say how to fix the input.

Ignore pure style preferences that the existing code does not follow.
