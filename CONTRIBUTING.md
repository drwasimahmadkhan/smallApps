# Adding an app

1. Find the idea in `catalog/source/<platform>.txt`. Its folder name is the slug of its name (lowercase, `&` becomes `and`, other symbols become `-`).
2. Create the folder and the required files:
   - **Web** `web/apps/<slug>/`: `logic.js` (UMD, exports `meta`, `inputs`, `compute`) and `logic.test.js`. Run `npm run gen` to create `index.html` and `README.md`.
   - **Windows** `windows/apps/<slug>/`: `core.py` (pure logic), `app.py` (`SPEC`), `test_core.py`. Run `python tools/gen_readme.py`.
   - **Android** `android/apps/<slug>/`: `src/main/logic/com/smallapps/<pkg>/Logic.kt` with `buildSpec()`, `src/main/java/.../MainActivity.kt`, `src/test/java/.../LogicTest.kt`. Add the slug to the `suite.txt` of its category in `android/suites/`, then run `python tools/apps.py readme`.
3. Write tests for normal use, edge cases and invalid input.
4. Run `python catalog/build_catalog.py` and every test suite. The idea becomes **built** automatically.
5. Open a pull request. CI and Cursor review it before merge.

## Quality bar

- Correct results, checked against a worked example in the tests.
- Clear labels with units and helpful error messages.
- No network calls, no tracking, data stays on the device.
- File tools preview first, ask before changing anything and never delete permanently.
