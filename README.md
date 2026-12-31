# smallApps

A curated catalog of **1000 small, genuinely useful apps** for Web, Windows and Android, in one repository. Every idea solves a real everyday problem (money, files, study, health, work, home); filler ideas were left out.

Each idea is listed on the showcase website with its status. An idea is marked **built** only when its code is in this repository and its tests pass in CI.

<!-- counts:start -->
| Platform | Ideas | Built and tested |
|---|---:|---:|
| Web | 450 | 450 |
| Windows | 300 | 300 |
| Android | 250 | 250 |
| **Total** | **1000** | **1000** |
<!-- counts:end -->

## Using the apps

- **[Calculator & Converter suite](web/suites/calculator-converter/)** merges 65 of the web apps into 15 tools with one search box. Open `web/suites/calculator-converter/index.html`, or use it on the website.
- **[Money Planner suite](web/suites/money/)** merges 46 of the web apps into 12 tools: budget, zakat, debts, loans, savings, salary and tax.
- **[Health Planner suite](web/suites/health/)** merges 35 of the web apps into 12 tools: weight, calories, water, exercise timers, sleep, blood pressure, medicines, pregnancy and child growth.
- **[Writing Desk suite](web/suites/text-writing/)** merges 45 of the web apps into 12 tools: one text box for counting, checking, cleaning and changing text, plus letters, a CV, social posts, word games, codes and numbers in words.
- **[Family Organiser suite](web/suites/family/)** merges 25 of the web apps into 11 tools: family spending and school fees, children, a family tree and emergency card, events and guests, birthdays and gifts, bills and meters, rent, car and repairs, pets and plants, belongings and moving, recipes and laundry symbols.
- **[Study Desk suite](web/suites/study/)** merges 30 of the web apps into 11 tools: marks, GPA and attendance, times tables, maths and science solvers, flashcards, quizzes, spelling, typing, an exam planner, Hijri dates and inheritance shares.
- **[Business Desk suite](web/suites/business/)** merges 45 of the web apps into 13 tools: invoices and quotes, prices and margins, customers, stock and shipping, profit and cash, staff pay and hiring, business plans, cards and letterhead, QR codes and barcodes, with your business details typed once.
- **[Planner & Travel suite](web/suites/planner-travel/)** merges 50 of the web apps into 13 tools: to-do lists, day plan and calendar, timers, world time, notes, habits and goals, work hours, home, and a trip's itinerary, budget, hotels, packing, visa papers and travel money.
- **[Design Studio suite](web/suites/design-media/)** merges 35 of the web apps into 13 tools: one picture chosen once for resizing, compressing, cropping, memes, watermarks, mockups and EXIF, plus colours and contrast, CSS, icons, drawing, ASCII art, recording, audio trimming and video to GIF.
- **[Developer & Security Toolbox suite](web/suites/dev-security/)** merges 74 of the web apps into 14 tools: formatters and validators for JSON, YAML, XML, SQL and CSV, encoders and decoders, regex, hashes, passwords, colours and CSS, cron, network look-ups and privacy checks.
- **[Android suites](android/suites/)** put all 250 Android apps into 9 APKs, one per category (Business, Education, Finance, Health & Fitness, Home & Family, Productivity, Religion & Lifestyle, Travel, Utilities). Each opens on a searchable list of its apps; every app keeps all its features. The single-app APKs are still built too.
- **[Windows category suites](windows/suites/)** put the 300 Windows apps into 9 apps, one per category: Business (25 apps), Developer Tools (35), Documents & PDF (35), Education (20), Files & Folders (50), Images & Media (40), Productivity (35), Security & Privacy (25) and System & Maintenance (35). Each opens one window with a search box and the category's apps in groups; choosing one opens that app's own window with every option. `cd windows && build.bat files-folders` builds `FilesFoldersSuite.exe` (`build.bat suites` builds all 9), and `run.bat files-folders` runs it from source. The single-app `.exe` files stay as they are.
- **Web apps** open in any browser, work offline and keep your data on your device. Open `web/apps/<app>/index.html` directly. The showcase website (GitHub Pages) is ready to deploy but is **not live yet**: GitHub Pages needs the repository to be public, or a paid GitHub plan for a private one.
- **Windows apps** build into single `.exe` files. There is no GitHub release yet. Until there is:
  - **Download from CI:** open the **Actions** tab, pick the newest green **CI** run on `main`, and download the `windows-exe` artifact at the bottom of the run page (you need to be signed in to GitHub). It is a zip holding the `.exe` of every app changed in that push. Artifacts are kept for 90 days.
  - **Build it yourself on Windows:** `cd windows && build.bat <app>` puts the `.exe` in `windows\dist`.
  - **Run from source:** `cd windows && pip install -r requirements.txt && run.bat <app>`.
- **Android apps** build into `.apk` files. Download the `android-apk` artifact from the newest green **CI** run in the same way, or build them with `cd android && ./gradlew assembleRelease` (needs the Android SDK). These APKs are signed with a debug key, so they are for testing and sideloading, not for the Play Store.

## Repository layout

| Folder | What is in it |
|---|---|
| `catalog/` | The 1000 ideas (`source/*.txt`) and the generated `ideas.json` the site reads |
| `web/` | Web apps (`apps/<slug>/logic.js` + tests), suites that merge them (`suites/<id>/`) and the shared form runtime |
| `windows/` | Windows apps (`apps/<slug>/core.py`, `app.py`, tests), category suites that bundle them (`suites/<suite>/suite.txt`) and the shared tkinter shell |
| `android/` | Android apps (Kotlin), the shared form activity and the category suites (`suites/<id>/suite.txt`) that bundle them |
| `site/`, `index.html` | The showcase website |
| `.github/workflows/` | CI, website deploy and release builds |
| `.cursor/` | Rules and review guide for Cursor |

## Development

```bash
# Web: generate pages and run all tests
cd web && npm ci && npm test

# Windows: logic and contract tests (GUI tests run on Windows CI)
cd windows && pip install -r requirements-dev.txt && python -m pytest

# Android: logic tests on the JVM, then full APK build (needs the Android SDK)
cd android/jvm-check && gradle check
cd android && ./gradlew testDebugUnitTest assembleRelease

# Catalog and README counts
python catalog/build_catalog.py
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for how to add an app.

## Releases

No release has been published yet. When one is wanted, push a tag such as `v1.0.0`: the release workflow tests and builds every Windows `.exe` and Android `.apk` and attaches them to a GitHub release.

## License

[MIT](LICENSE)
