---
name: factory-fix
description: Run one round of the smallApps factory loop - audit a set of apps, fix real bugs with tests, rescore, and open a pull request. Use when asked to audit, test or fix apps in this repository.
---

Arguments: a platform (`web`, `windows`, `android`), app names, or nothing. With nothing, pick the 10 lowest-scoring apps in `quality/scores.json` that no open pull request touches.

1. Read `CLAUDE.md` and `quality/FACTORY.md`. List the open pull requests and the files they change.
2. Run `bash scripts/check.sh` for a baseline. If a suite is already red, fix that first.
3. For each app, read the logic, its tests and its README. Work out at least one normal, one edge and one bad-input example by hand, then compare with what the code returns.
4. For each real bug, add a test that fails, then fix the code. Leave style alone. If a shared file is the cause, fix it there and run that whole platform's suite.
5. Update the app's marks and note in `quality/reviews/<platform>.json` honestly, then run the generators.
6. Run `bash scripts/check.sh` again. Every suite must pass.
7. Push a branch and open one pull request. List each bug, the example that proves it, the test added, the check results, and what was not tested. Do not merge.

If no real bugs are found, say so. Do not invent changes.
