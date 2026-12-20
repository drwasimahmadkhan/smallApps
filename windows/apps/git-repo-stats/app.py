"""Git Repo Stats — commits and contributors summary, read straight from the .git folder."""
import zlib

import core
from smallapps_win.spec import Input, Result, fail

CURRENT, ALL, NAMED = "Current branch (HEAD)", "All local branches", "The branch or tag named below"
PEOPLE, MONTHS, YEARS, WEEKDAYS, RECENT = ("Contributors", "Commits by month", "Commits by year",
                                          "Commits by weekday", "Latest commits")
VIEWS = [PEOPLE, MONTHS, YEARS, WEEKDAYS, RECENT]


def compute(v: dict) -> Result:
    view = v.get("view") or PEOPLE
    if view not in VIEWS:
        fail("Choose what to show.")
    since = core.parse_day(v.get("since"), "From date")
    until = core.parse_day(v.get("until"), "To date")
    if since and until and since > until:
        fail("The From date is after the To date.")
    repo = core.Repo(v.get("folder"))
    try:
        which = v.get("which") or CURRENT
        if which == ALL:
            br = repo.branches()
            if not br:
                fail("This repository has no branches yet (no commits).")
            tips, label = [repo.peel(h) for h in sorted(set(br.values()))], f"all {len(br)} local branches"
        elif which == NAMED:
            name = str(v.get("branch") or "").strip()
            if not name:
                fail("Type the branch or tag name, or choose Current branch.")
            tip, label = repo.resolve(name)
            tips = [tip]
        else:
            hx = repo.ref("HEAD")
            if not hx:
                fail(f"The current branch ({repo.head_name()}) has no commits yet.")
            tips, label = [repo.peel(hx)], repo.head_name()
        commits, missing = core.walk(repo, tips)
        mm_file = repo.work / ".mailmap"
        mm = core.read_mailmap(mm_file.read_text(encoding="utf-8", errors="replace")) if mm_file.is_file() else {}
    except (core.GitError, OSError, zlib.error) as e:
        fail(f"The repository could not be read: {e}. If it is in use, close Git tools and try again.")
    finally:
        repo.close()
    all_count = len(commits)
    for c in commits:
        c.name, c.email = core.map_person(mm, c.name, c.email)
    merges = sum(1 for c in commits if len(c.parents) > 1)
    if not v.get("merges"):
        commits = [c for c in commits if len(c.parents) <= 1]
    commits = [c for c in commits if (not since or c.when.date() >= since) and (not until or c.when.date() <= until)]
    if not commits:
        fail("No commits match: check the dates" + (" or tick Count merge commits." if merges and not v.get("merges") else "."))
    people = core.contributors(commits, "email" if v.get("group") != "Name" else "name")
    total = len(commits)
    first = min(c.when for c in commits)
    last = max(c.when for c in commits)
    months = core.by_period(commits, "%Y-%m")
    busiest = max(months, key=lambda m: m[1])
    items = [("Commits", f"{total:,}"), ("Contributors", f"{len(people):,}"),
             ("First commit", first.strftime("%d %b %Y")), ("Latest commit", last.strftime("%d %b %Y")),
             ("Merge commits", f"{merges:,} of {all_count:,}" + ("" if v.get("merges") else " (left out)")),
             ("Busiest month", f"{busiest[0]} ({busiest[1]:,} commits)"),
             ("Active days", f"{len({c.when.date() for c in commits}):,}"), ("History of", label)]
    notes = []
    if since or until:
        notes.append(f"Only commits dated {since or 'the start'} to {until or 'today'}.")
    if missing or repo.shallow:
        notes.append("This is a shallow or partial clone, so older history is not here and is not counted.")
    if mm:
        notes.append("Names and e-mails were merged using the project's .mailmap.")
    notes.append("Dates are the author's own date and time zone, as git log shows them.")
    if view == PEOPLE:
        cols = ["Contributor", "E-mail", "Commits", "Share", "First commit", "Latest commit", "Active days"]
        rows = [[p["name"], p["email"], p["commits"], f"{p['commits'] / total * 100:.1f}%", str(p["first"]),
                 str(p["last"]), p["days"]] for p in people]
    elif view in (MONTHS, YEARS):
        per = months if view == MONTHS else core.by_period(commits, "%Y")
        top = max(n for _, n, _ in per)
        cols = [view.split()[-1].title()[:-1], "Commits", "Contributors", "Chart"]
        rows = [[k, n, a, "█" * round(n / top * 30) if n else ""] for k, n, a in per]
    elif view == WEEKDAYS:
        cols = ["Day", "Commits", "Share", "Busiest hour"]
        rows = [[d, n, f"{n / total * 100:.1f}%", h] for d, n, h in core.by_weekday(commits)]
    else:
        latest = sorted(commits, key=lambda c: (c.committed, c.when), reverse=True)[:100]
        cols = ["Date", "Author", "Commit", "Message"]
        rows = [[c.when.strftime("%Y-%m-%d %H:%M"), c.name, c.sha.hex()[:8], c.subject[:120]] for c in latest]
        notes.insert(0, f"The latest {len(rows)} of {total:,} commits, newest first.")
    return Result(items=items, columns=cols, rows=rows, note=" ".join(notes))


SPEC = {
    "slug": "git-repo-stats",
    "name": "Git Repo Stats",
    "tagline": "Commits and contributors summary",
    "button": "Count",
    "inputs": [
        Input("folder", "Project folder", "folder", help="The folder with the .git folder. Git does not need to be installed"),
        Input("which", "Count the history of", "select", value=CURRENT, options=[CURRENT, ALL, NAMED]),
        Input("branch", "Branch or tag", help="e.g. main, develop, v1.2 or origin/main"),
        Input("view", "Show", "select", value=PEOPLE, options=VIEWS),
        Input("since", "From date", help="Optional, e.g. 2026-01-01"),
        Input("until", "To date", help="Optional, e.g. 2026-12-31"),
        Input("group", "Same person when the same", "select", value="E-mail", options=["E-mail", "Name"]),
        Input("merges", "Count merge commits (as git log does)", "check", True),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
