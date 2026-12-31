# Developer & Security Toolbox

One page that merges the 74 Developer Tools and Security & Privacy web apps into 14 tools.

- **Paste once, see it every way:** one JSON box is formatted, queried with a JSON path and checked against a schema; one table is shown sorted, as JSON and as a Markdown table; one text is shown in Base64, URL encoding, HTML entities and escaped for code; one password is checked for strength and for a leaked database.
- **Search box with answers:** `base64 hello`, `md5 hello`, `chmod 755`, `http 429`, `port 5432`, `192.168.1.0/24`, `#ff8800`, `cron */15 9-17 * * 1-5`, `1700000000`, `1.2.3 vs 1.10.0`, `1.5 GB in MiB`, `slug Hello World`, `password`, `is http://… safe`, or the name of a tool.
- **Your site once:** the business name, website, email and country start both the privacy policy and the terms of service.
- Code is shown first in a fixed-width font, and can be copied or downloaded as the file it is (`.gitignore`, `robots.txt`, `sitemap.xml`…).

Everything is worked out on your device and works offline. What the single apps never keep (passwords, secret texts, tokens, backup codes, opened files) is not kept here either; the rest is kept in this browser only.

## Tools and the apps they merge

| Tool | Tabs: apps |
|---|---|
| Format & validate | JSON: `json-formatter-and-validator`, `json-path-tester`, `json-schema-validator` · YAML ↔ JSON: `yaml-json-converter` · XML: `xml-formatter` · SQL: `sql-formatter` |
| CSV & tables | CSV: `csv-viewer`, `csv-to-json-converter`, `table-to-markdown` · JSON to CSV: `json-to-csv-converter` · Markdown table: `markdown-table-generator` |
| Encode & decode | Base64, URL & HTML: `base64-encoder-decoder`, `url-encoder-decoder`, `html-entity-encoder`, `text-escape-tool` · Unicode & length: `unicode-inspector`, `string-length-counter` · `jwt-decoder`, `image-to-base64`, `qr-code-reader` |
| Text for code | `regex-tester`, `text-diff-checker`, `slug-generator`, `case-converter-for-code`, `lorem-ipsum-generator`, `mock-data-generator`, `snippet-manager` |
| Time & cron | `unix-timestamp-converter`, `epoch-batch-converter`, `cron-expression-explainer`, `crontab-generator` |
| Project files | `gitignore-builder`, `dockerfile-linter`, `env-file-validator`, `git-commit-message-helper`, `semantic-version-comparator`, `license-picker`, `chmod-calculator` |
| Colours & CSS | `color-converter`, `css-gradient-generator`, `box-shadow-generator`, `svg-optimizer`, `responsive-breakpoint-tester` |
| Web pages & SEO | `meta-tag-generator`, `robots-txt-generator`, `sitemap-xml-generator`, `markdown-previewer`, `html-to-markdown-converter` |
| Network & APIs | `query-string-parser`, `api-request-builder`, `ip-subnet-calculator` |
| Look up | `http-status-code-reference`, `port-number-reference`, `mime-type-lookup`, `keycode-finder`, `big-o-cheat-sheet`, `byte-size-converter` |
| Passwords & keys | `password-generator`, `passphrase-generator`, `random-pin-generator` · Check a password: `password-strength-meter`, `password-hash-strength-checker` · `uuid-generator`, `2fa-backup-code-formatter`, `text-encryptor-aes` |
| Hashes & checksums | `hash-generator`, `file-hash-checker` |
| Safety checks | `phishing-link-checker`, `email-header-analyzer`, `secure-note-shredder`, `data-breach-hygiene-checklist` |
| Privacy policy & terms | `privacy-policy-generator`, `terms-of-service-generator` (your site typed once) · `cookie-banner-generator` |

Every option of every app is on its card or tab; nothing is fixed or hidden (a test checks this), and for every app that is not random the suite's answer is the single app's answer for the same values (a test checks this too). Every app fits, so none is left out. A few differ a little from their single page:

- **CSV:** the viewer starts in file order, since a pasted table has no *Amount (Rs)* column to sort by; the single app starts sorted by it.
- **Colour:** the HEX code is shown as the main answer beside the colour swatch.
- **Image to Base64:** the data URI is given, but no preview picture is drawn above it.
- **QR code and Key codes:** the picture is decoded and the key is caught here, as the single pages do, then handed to the same `compute`.

## How it is built

The sums are not copied: every tool calls the tested `compute` of the single apps in `web/apps/`.

| File | Holds |
|---|---|
| `tools.js` | Which tools there are, which apps each one merges, `PROFILE` (your site, typed once) and the QR picture reader |
| `answer.js` | Answers for the search box |
| `screens.js` | Starts the page; catches keys for Key codes |
| `../../shared/suite-core.js`, `suite.js`, `suite.css` | Shared by all suites |
| `index.html` | Made by `npm run gen` in `web/`; do not edit it |

## Test

```bash
cd web && node --test "suites/**/*.test.js"
```
