"""Vocabulary Trainer — words with spaced practice."""
from datetime import date
from pathlib import Path

import core
from smallapps_win.spec import Input, Result, fail, number

ASK, CHECK, ADD, PROGRESS = "Ask me the next word", "Check my answer", "Add a word", "My progress"
ACTIONS = [ASK, CHECK, ADD, PROGRESS]
DIRECTIONS = {"Word → meaning": (core.W2M,), "Meaning → word": (core.M2W,), "Both ways": (core.W2M, core.M2W)}
_ASKED: dict[str, tuple] = {}  # list file -> (word key, direction) that was last shown as a question


def compute(v: dict, today: date | None = None) -> Result:
    today = today or date.today()
    action = v.get("action") or ASK
    if action not in ACTIONS:
        fail("Choose what to do.")
    lst = core.list_path(v.get("list"), must_exist=action != ADD)
    dirs = DIRECTIONS.get(v.get("direction") or "Word → meaning")
    if dirs is None:
        fail("Choose the practice direction.")
    per_day = int(number(v.get("new_per_day") or "10", "New words per day", integer=True, minimum=0, maximum=500))
    if action == ADD:
        w = core.field_text(v.get("word"), "Word")
        m = core.field_text(v.get("meaning"), "Meaning")
        ex = core.field_text(v.get("example"), "Example", required=False)
        words = core.load_words(lst)
        if any(x.key == core.key(w) for x in words):
            fail(f"\"{w}\" is already in the list. Put extra meanings in its row, separated by ;")
        core.append(lst, core.LIST_COLS, [w, m, ex])
        return Result(items=[("Added", f"{w} = {m}"), ("Words in the list", str(len(words) + 1))],
                      note=f"Saved to {lst}.")
    words = core.load_words(lst)
    if not words:
        fail(f"{lst.name} has no words yet. Add a word first, or fill it in Excel (Word, Meaning, Example).")
    log = core.log_path(lst)
    items, info = core.load_progress(words, log, today)
    if action == PROGRESS:
        return progress(items, info, dirs, today, per_day, log)
    q = core.queue(items, dirs, today, per_day)
    slot = str(lst.resolve()).casefold()
    head, note = [], ""
    if action == CHECK:
        if not q:
            fail("No word is waiting now. " + upcoming(items, dirs, today))
        it = q[0]
        if _ASKED.get(slot) != (it.word.key, it.direction):
            fail("Choose Ask me the next word first, so your answer is checked against the word you saw.")
        answer = core.clean(v.get("answer"))
        if not answer:
            fail("Type your answer first (or ? if you do not know it).")
        if len(answer) > core.MAX_TEXT:
            fail("The answer is too long.")
        if answer[:1] in ("=", "+", "@"):
            answer = "'" + answer  # kept as text when the practice file is opened in Excel
        result, closest = core.judge(answer, it.expected)
        core.append(log, core.LOG_COLS, [today.isoformat(), it.word.word, it.direction, answer, result])
        items, info = core.load_progress(words, log, today)
        after = items[(it.word.key, it.direction)]
        verdict = {core.RIGHT: "Right!", core.ALMOST: "Almost: check the spelling.", core.WRONG: "Not quite."}[result]
        when = "later today" if result == core.WRONG else f"on {after.due.strftime('%d-%b-%Y')} ({core.box_name(after)})"
        head = [("Result", verdict), ("Correct answer", it.expected), ("Asked", it.prompt)]
        if it.word.example:
            head.append(("Example", it.word.example))
        note = f"You will be asked \"{it.prompt}\" again {when}. "
        q = core.queue(items, dirs, today, per_day)
    if not q:
        _ASKED.pop(slot, None)
        return Result(items=head + [("Next", "nothing more today"), ("Answers today", str(info["today"]))],
                      note=note + upcoming(items, dirs, today))
    nxt = q[0]
    _ASKED[slot] = (nxt.word.key, nxt.direction)
    ask = "What does this word mean?" if nxt.direction == core.W2M else "Which word means this?"
    return Result(items=head + [("Next question", ask), ("Waiting", f"{len(q)} ({core.box_name(nxt)})"),
                                ("Answers today", str(info["today"]))],
                  text=nxt.prompt,
                  note=note + "Type your answer in Your answer, choose Check my answer and press Go.")


def upcoming(items, dirs, today) -> str:
    dues = [it.due for (k, d), it in items.items() if d in dirs and it.due and it.due > today]
    if any(it.due is None for (k, d), it in items.items() if d in dirs):
        return "Today's new words are done; raise New words per day to learn more."
    return f"Next practice is due on {min(dues).strftime('%d-%b-%Y')}." if dues else ""


def progress(items, info, dirs, today, per_day, log) -> Result:
    rows = []
    boxes = {}
    for (k, d), it in sorted(items.items(), key=lambda kv: (kv[1].word.row, kv[0][1])):
        if d not in dirs:
            continue
        b = core.box_name(it)
        boxes[b] = boxes.get(b, 0) + 1
        tries = it.right + it.wrong
        rows.append([it.word.word, it.word.meaning, d, b, it.due.strftime("%d-%b-%Y") if it.due else "",
                     it.right, it.wrong, f"{it.right / tries * 100:.0f}%" if tries else ""])
    total = len(rows)
    acc = f"{info['right7'] / info['total7'] * 100:.0f}% of {info['total7']}" if info["total7"] else "no answers yet"
    q = core.queue(items, dirs, today, per_day)
    note = f"Answers are kept in {log.name} next to the word list."
    if info["orphans"]:
        note += f" {info['orphans']} answer(s) are for words no longer in the list and are ignored."
    return Result(items=[("Mastered", f"{boxes.get('mastered', 0)} of {total}"), ("Waiting today", str(len(q))),
                         ("New", str(boxes.get("new", 0))), ("Right in the last 7 days", acc),
                         ("Learning (boxes 1-5)", str(sum(n for b, n in boxes.items() if b.startswith("box"))))],
                  columns=["Word", "Meaning", "Direction", "Box", "Next practice", "Right", "Wrong", "Score"],
                  rows=rows, note=note)


SPEC = {
    "slug": "vocabulary-trainer",
    "name": "Vocabulary Trainer",
    "tagline": "Words with spaced practice",
    "button": "Go",
    "inputs": [
        Input("list", "Word list (.csv)", "file", value=str(Path.home() / "Documents" / "Vocabulary.csv"),
              filetypes=core.CSV_TYPES, new_ok=True,
              help="Columns Word, Meaning, Example (meanings in Urdu are fine). Type a new name to start a new list"),
        Input("action", "What to do", "select", value=ASK, options=ACTIONS),
        Input("answer", "Your answer", help="Several meanings? Any one is enough. ? if you do not know"),
        Input("direction", "Practise", "select", value="Word → meaning", options=list(DIRECTIONS)),
        Input("word", "Word (Add a word)"),
        Input("meaning", "Meaning (Add a word)", help="Several meanings: separate them with ;"),
        Input("example", "Example sentence (optional)"),
        Input("new_per_day", "New words per day", value="10"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
