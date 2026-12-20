#!/usr/bin/env python3
"""Quality scorecard for every built app.

Automated checks (measured from the code, 60 points):
  tests     15  at least 4 test cases            (minimum to pass: 3)
  asserts   10  at least 8 assertions            (minimum: 5)
  errors    10  a test proves bad input is refused (minimum: 1 such test)
  validate  10  the logic rejects bad input with a friendly message
  depth     10  at least 3 inputs and 3 result lines or a table
  docs       5  README with what the app does

Review (scored by a reviewer against the app's purpose, 40 points), from quality/reviews/*.json:
  useful    10  solves a real everyday need, not filler
  complete  10  the core job is fully done, not a stub
  correct   10  results checked against a known answer or reference
  edges     10  sensible on empty, zero, huge, odd and wrong inputs

An app passes when it meets every automated minimum, has a review, and scores at least 70.
Usage: score.py            write quality/scores.json and QUALITY.md
       score.py --check    fail if any built app is below the bar (used by CI)
"""
import json, re, sys
from pathlib import Path

R = Path(__file__).resolve().parent.parent
PASS = 70


def read(p):
    return p.read_text(encoding="utf-8") if p.exists() else ""


def files(idea):
    d = R / idea["path"]
    if idea["platform"] == "web":
        return read(d / "logic.js"), read(d / "logic.test.js"), read(d / "README.md")
    if idea["platform"] == "windows":
        return read(d / "core.py") + read(d / "app.py"), read(d / "test_core.py"), read(d / "README.md")
    pkg = re.sub(r"^([0-9])", r"a\1", idea["slug"].replace("-", ""))
    return (read(d / f"src/main/logic/com/smallapps/{pkg}/Logic.kt"),
            read(d / f"src/test/java/com/smallapps/{pkg}/LogicTest.kt"), read(d / "README.md"))


def measure(idea):
    logic, test, readme = files(idea)
    p = idea["platform"]
    if p == "web":
        tests = len(re.findall(r"(?<![.\w])test\(", test))  # not regex .test( calls
        asserts = len(re.findall(r"\bassert\.\w+\(", test))
        errors = len(re.findall(r"assert\.(throws|rejects)\(", test))
        validate = len(re.findall(r"\bL\.(fail|num|parseDate|choice)\(|\bfail\(|throw new", logic))
        inputs = len(re.findall(r"\{\s*id:\s*'", logic))
        outputs = len(re.findall(r"\{\s*label:", logic)) + (3 if re.search(r"\btable\s*:|\brows\s*:|\btext\s*:|\bbars\s*:|\bconvert", logic) else 0)
    elif p == "windows":
        tests = len(re.findall(r"^def test_", test, re.M))
        asserts = len(re.findall(r"^\s*assert\b", test, re.M)) + len(re.findall(r"pytest\.raises", test))
        errors = len(re.findall(r"pytest\.raises", test))
        validate = len(re.findall(r"\bfail\(|raise InputError|\bnumber\(", logic))
        inputs = len(re.findall(r"\bInput\(", logic))
        outputs = 3 if re.search(r"Result\(", logic) else 0
    else:
        tests = len(re.findall(r"@Test", test))
        asserts = len(re.findall(r"\bassert\w*\(", test))
        errors = len(re.findall(r"assertThrows\(", test))
        validate = len(re.findall(r"\bfail\(|Num\.parse|Dates\.parse", logic))
        inputs = len(re.findall(r"\bField\(", logic))
        outputs = len(re.findall(r'" to ', logic)) + (3 if re.search(r"\brows\s*=|\btext\s*=", logic) else 0)
    m = dict(tests=tests, asserts=asserts, errors=errors, validate=validate, inputs=inputs, outputs=outputs, readme=len(readme))
    pts = dict(
        tests=15 if tests >= 4 else 10 if tests >= 3 else 0,
        asserts=10 if asserts >= 8 else 6 if asserts >= 5 else 0,
        errors=10 if errors >= 1 else 0,
        validate=10 if validate >= 2 else 5 if validate == 1 else 0,
        depth=(5 if inputs >= 3 else 3 if inputs >= 1 else 0) + (5 if outputs >= 3 else 2 if outputs >= 1 else 0),
        docs=5 if len(readme) > 150 else 0,
    )
    minimum = tests >= 3 and asserts >= 5 and errors >= 1
    return m, pts, minimum


def main():
    ideas = [i for i in json.loads(read(R / "catalog/ideas.json"))["ideas"] if i["status"] == "built"]
    reviews = {}
    for f in sorted((R / "quality/reviews").glob("*.json"), key=lambda f: ("-" in f.stem, [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", f.name)])):  # base files first, then batches in number order (b9 before b10), so later re-audits override
        reviews.update(json.loads(read(f)))
    out, bad = [], []
    for i in ideas:
        key = f'{i["platform"]}/{i["slug"]}'
        m, pts, minimum = measure(i)
        rv = reviews.get(key)
        rpts = {k: rv[k] for k in ("useful", "complete", "correct", "edges")} if rv else {}
        score = sum(pts.values()) + sum(rpts.values())
        ok = minimum and rv is not None and score >= PASS and all(v >= 5 for v in rpts.values())
        why = [] if ok else [w for w, c in [("fewer than 3 tests, 5 assertions or no bad-input test", not minimum),
                                              ("not reviewed yet", rv is None), (f"score below {PASS}", score < PASS),
                                              ("a review mark below 5 of 10", rv is not None and any(v < 5 for v in rpts.values()))] if c]
        out.append(dict(key=key, name=i["name"], platform=i["platform"], score=score, passed=ok, auto=pts, review=rpts,
                        measured=m, note=(rv or {}).get("note", ""), problems=why))
        if not ok:
            bad.append(f"{key}: {score}/100, " + "; ".join(why))
    avg = sum(o["score"] for o in out) / max(1, len(out))
    scores_txt = json.dumps(dict(pass_mark=PASS, average=round(avg, 1), apps=out), indent=1) + "\n"
    rows = "\n".join(f'| {o["name"]} | {o["platform"]} | {o["score"]} | {"pass" if o["passed"] else "FAIL: " + "; ".join(o["problems"])} |' for o in sorted(out, key=lambda o: (o["platform"], o["name"])))
    quality_txt = ("# Quality scorecard\n\n" + __doc__.split("Usage:")[0].strip() + f"\n\n**{sum(o['passed'] for o in out)} of {len(out)} built apps pass. Average score {avg:.1f}/100.**\n\n"
        "Regenerate with `python quality/score.py`. CI runs `python quality/score.py --check`.\n\n| App | Platform | Score | Result |\n|---|---|---|---|\n" + rows + "\n")
    if "--check" in sys.argv:
        stale = [n for n, t in (("quality/scores.json", scores_txt), ("QUALITY.md", quality_txt))
                 if not (R / n).exists() or read(R / n) != t]
        if bad:
            print(f"{len(bad)} app(s) below the quality bar:\n" + "\n".join(bad))
        if stale:
            print("out of date, run python quality/score.py: " + ", ".join(stale))
        if bad or stale:
            sys.exit(1)
        print(f"quality: all {len(out)} built apps pass (average {avg:.1f}/100)"); return
    (R / "quality/scores.json").write_text(scores_txt, encoding="utf-8")
    (R / "QUALITY.md").write_text(quality_txt, encoding="utf-8")
    print(f"{sum(o['passed'] for o in out)}/{len(out)} pass, average {avg:.1f}")
    print("\n".join(bad[:400]))


if __name__ == "__main__":
    main()
