# smallApps

Monorepo of 1000 small offline apps: `web/` (JS), `windows/` (Python + tkinter), `android/` (Kotlin).

Read before changing code: `quality/FACTORY.md` (the factory loop), `CONTRIBUTING.md` (required files),
`.cursor/rules/*.mdc` (rules for each platform) and `.cursor/BUGBOT.md` (what to look for in review).

## Testing

`bash scripts/check.sh` runs all suites side by side; name one or more to run only those: `catalog web windows android`.
In a cloud session `scripts/cloud-setup.sh` installs the dependencies at start.

- Run it in the background: the Android suite can take longer than the default command timeout.
- GitHub Actions may be blocked by the account's quota. A job that "was not started" is a billing block, not a code failure. Use `scripts/check.sh` and paste its result in the pull request.
- Android lint, APK builds and `.exe` builds are not covered by `check.sh`. Say so in the pull request when a change affects them.
- `OcrAccuracyTest` draws text with the computer's own fonts, so its result can differ between Windows and Linux.

## Rules

- Never weaken, skip or delete a test to make it pass. Work out expected values by hand.
- Never edit generated files. Run the generators: `npm run gen` in `web/`, `python windows/tools/gen_readme.py`, `python android/tools/apps.py readme`, `python catalog/build_catalog.py`, `python quality/score.py`.
- Work on a branch and open a pull request. Never push to `main` or merge without the owner's approval.
- Check open pull requests first so the same bug is not fixed twice.
