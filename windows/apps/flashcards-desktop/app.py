"""Flashcards (desktop) — spaced repetition offline."""
from datetime import date
from pathlib import Path

import core
from smallapps_win.spec import Input, Result, fail, number

NEXT, ANSWER, ADD, OVERVIEW = "Show the next card", "Show the answer", "Add a card", "Deck overview"
GRADE = {"Again (forgot it)": "Again", "Hard (remembered with effort)": "Hard", "Good (remembered)": "Good",
         "Easy (knew it at once)": "Easy"}
ACTIONS = [NEXT, ANSWER, *GRADE, ADD, OVERVIEW]
_SHOWN: dict[str, str] = {}  # deck -> the card whose answer was shown last (a grade is only taken for that card)


def compute(v: dict, today: date | None = None) -> Result:
    today = today or date.today()
    action = v.get("action") or NEXT
    if action not in ACTIONS:
        fail("Choose what to do.")
    deck = core.deck_path(v.get("deck"), must_exist=action != ADD)
    per_day = int(number(v.get("new_per_day") or "20", "New cards per day", integer=True, minimum=0, maximum=500))
    if action == ADD:
        front = core.card_text(v.get("front"), "Front")
        back = core.card_text(v.get("back"), "Back")
        cards = core.load_deck(deck)
        if any(c.key == core.key(front) for c in cards):
            fail(f"The deck already has a card \"{core.clean(front)[:60]}\". Change the front to make a new card.")
        core.append(deck, core.DECK_COLS, [front, back])
        n = len(core.load_deck(deck))
        return Result(items=[("Added", core.clean(front)[:80]), ("Cards in the deck", str(n))],
                      note=f"Saved to {deck}. Add more, or choose Show the next card to study.")
    cards = core.load_deck(deck)
    if not cards:
        fail(f"{deck.name} has no cards yet. Add a card first, or fill it in Excel (Front, Back).")
    log = core.log_path(deck)
    info = core.replay(cards, log, today)
    if action == OVERVIEW:
        return overview(cards, info, today, per_day, log)
    q = core.queue(cards, today, per_day)
    recorded = ""
    if action in GRADE:
        if not q:
            fail("No card is waiting now, so there is nothing to grade. " + next_due(cards, today))
        c = q[0]
        k = str(deck.resolve()).casefold()
        if _SHOWN.get(k) != c.key:
            fail(f"Choose Show the answer first, so the grade goes to the card you just saw "
                 f"(\"{core.clean(c.front)[:50]}\").")
        _SHOWN.pop(k, None)
        g = GRADE[action]
        core.append(log, core.LOG_COLS, [today.isoformat(), c.front, g])
        cards = core.load_deck(deck)
        info = core.replay(cards, log, today)
        c2 = next(x for x in cards if x.key == c.key)
        when = "again today" if g == "Again" else f"in {c2.interval} day{'s' if c2.interval != 1 else ''} ({core.show(c2.due)})"
        recorded = f"Recorded {g} for \"{core.clean(c.front)[:50]}\": you will see it {when}. "
        q = core.queue(cards, today, per_day)
    if not q:
        return Result(items=[("All done for today", "no cards waiting"), ("Answers today", str(info["today"]))],
                      note=recorded + next_due(cards, today))
    c = q[0]
    left = len(q)
    kind = "new card" if c.due is None else ("again" if c.last == today else "review")
    items = [("Card", f"1 of {left} waiting ({kind})")]
    if action == ANSWER:
        _SHOWN[str(deck.resolve()).casefold()] = c.key
        text = f"{c.front}\n\n— Answer —\n\n{c.back or '(no back text)'}"
        note = "How well did you know it? Choose Again, Hard, Good or Easy."
    else:
        text = c.front
        note = recorded + "Say or write the answer, then choose Show the answer."
    items += [("Answers today", str(info["today"])), ("Deck", f"{len(cards)} cards")]
    return Result(items=items, text=text, note=note)


def next_due(cards, today) -> str:
    upcoming = [c.due for c in cards if c.due is not None and c.due > today]
    if any(c.due is None for c in cards):
        return "Today's new cards are done (raise New cards per day to learn more)."
    return f"Next card is due on {core.show(min(upcoming))}." if upcoming else ""


def overview(cards, info, today, per_day, log) -> Result:
    counts = {s: 0 for s in ("new", "due", "learning", "learned")}
    for c in cards:
        counts[core.status(c, today)] += 1
    rows = [[c.front.replace("\n", " ⏎ ")[:80], c.back.replace("\n", " ⏎ ")[:80], core.status(c, today), c.reviews,
             c.last_grade, c.interval if c.due else "", core.show(c.due), f"{c.ease:.2f}" if c.due else ""]
            for c in sorted(cards, key=lambda c: (c.due or date.max, c.row))]
    acc = f"{info['correct30'] / info['total30'] * 100:.0f}% of {info['total30']}" if info["total30"] else "no answers yet"
    note = f"Progress is kept in {log.name} next to the deck (one row per answer). 'Learned' means the next review " \
           "is 21 or more days away."
    if info["orphans"]:
        note += f" {info['orphans']} answer(s) belong to cards no longer in the deck (renamed or deleted) and are ignored."
    q = core.queue(cards, today, per_day)
    return Result(items=[("Waiting today", str(len(q))), ("New", str(counts["new"])), ("Learning", str(counts["learning"])),
                         ("Learned", str(counts["learned"])), ("Remembered (last 30 days)", acc),
                         ("Cards", str(len(cards)))],
                  columns=["Front", "Back", "Status", "Answers", "Last answer", "Interval (days)", "Next review", "Ease"],
                  rows=rows, note=note)


SPEC = {
    "slug": "flashcards-desktop",
    "name": "Flashcards (desktop)",
    "tagline": "Spaced repetition offline",
    "button": "Go",
    "inputs": [
        Input("deck", "Deck file (.csv)", "file", value=str(Path.home() / "Documents" / "Flashcards.csv"),
              filetypes=core.CSV_TYPES, new_ok=True,
              help="Columns Front and Back; Anki/Quizlet tab-separated exports also work. Type a new name to start "
                   "a new deck"),
        Input("action", "What to do", "select", value=NEXT, options=ACTIONS,
              help="Study: Show the next card, then Show the answer, then grade it"),
        Input("front", "Front (Add a card)", "multiline", help="The question, word or prompt"),
        Input("back", "Back (Add a card)", "multiline", help="The answer"),
        Input("new_per_day", "New cards per day", value="20"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
