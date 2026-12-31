# Writing Desk

One page that merges the 45 Text & Writing web apps into 12 tools.

- **Type your text once:** one box, kept on this device, is used by every tool under *Your text*. The same words are counted, checked for readability, cleaned, sorted, changed to another case, read aloud and checked against the limit of a social post.
- **Search box with answers:** `125000 in words`, `1.5 lakh in urdu`, `sos in morse`, `rot13 hello`, `anagram listen silent`, `uppercase hello world`, `acronym portable document format`, or the name of a tool.
- **Your details once:** your name, email, phone and city start the cover letter, the CV and the letter. One list of names is used to pick winners and to shuffle or split into groups.
- **One box, several answers:** a message in Morse, Braille and a cipher at once; an amount in English and Urdu words; rows from Excel as a lined-up table and as CSV.
- A changed text is shown first, and can be copied or downloaded on its own.

Everything is worked out on your device and works offline. What you type is kept in this browser only; an opened file is not kept.

## Tools and the apps they merge

| Tool | Tabs: apps |
|---|---|
| Count words | Words & paragraphs: `word-counter`, `paragraph-counter` · Full report: `text-statistics-report` |
| Check the writing | Readability: `readability-score` · Word frequency: `word-frequency-counter`, `keyword-density-checker` · Summary: `text-summarizer-extractive` · Sentences: `sentence-splitter` |
| Clean up | Tidy text: `text-cleaner` · Hidden characters: `invisible-character-detector`, `whitespace-visualizer` · Repeated lines: `remove-duplicate-lines` · Find & replace: `find-and-replace` |
| Change text | Case: `case-converter` · Sort lines: `sort-lines` · Reverse: `text-reverser` · Number lines: `line-numberer` · Add to each line: `bulk-text-prefix-suffix` |
| Columns & tables | Rows: `plain-text-table-formatter`, `text-to-columns-splitter` |
| Read aloud & type | Read aloud & time it: `text-to-speech-reader`, `speech-timer-estimator` · Typing test: `typing-speed-test` |
| Letters & documents | `letter-writer`, `email-template-builder`, `cover-letter-builder`, `resume-builder`, `meeting-minutes-template`, `citation-generator` |
| Social posts | Post length: `character-counter-for-social` · `hashtag-generator`, `headline-analyzer`, `emoji-picker` |
| Word games | `anagram-finder`, `palindrome-checker`, `acronym-generator`, `story-prompt-generator` |
| Pick & shuffle | `name-picker`, `list-randomizer` |
| Codes & scripts | Morse, Braille & ciphers: `morse-code-translator`, `braille-translator`, `rot13-caesar-cipher` · Roman Urdu to Urdu: `roman-urdu-to-urdu-helper` |
| Numbers in words | `number-to-words`, `number-to-urdu-words` (the amount can be typed as `1.5 lakh`) |

Every option of every app is on its card, under *Options*; nothing is fixed or hidden for good (a test checks this). Every app fits, so none is left out. Two differ a little from their single page:

- **Typing test:** the clock starts at the first key, as in the [single app](../../apps/typing-speed-test/), but the speed is worked out again at each key rather than four times a second while you pause.
- **Read aloud and Morse sound** use the browser's own voice and sound, as the single apps do; ticking *Read aloud* or *Play sound* starts them.

## How it is built

The sums are not copied: every tool calls the tested `compute` of the single apps in `web/apps/`.

| File | Holds |
|---|---|
| `tools.js` | Which tools there are, which apps each one merges, and `PROFILE`: what a person types once |
| `answer.js` | Answers for the search box |
| `screens.js` | The glance at your text on the first page |
| `../../shared/suite-core.js`, `suite.js`, `suite.css` | Shared by all suites |
| `index.html` | Made by `npm run gen` in `web/`; do not edit it |

## Test

```bash
cd web && node --test "suites/**/*.test.js"
```
