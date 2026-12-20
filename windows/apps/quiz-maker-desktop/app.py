"""Quiz Maker (desktop) — make and take quizzes offline."""
import re
from datetime import date

import core
from smallapps_win.spec import Input, Result, fail

ADD, PAPER, KEY, MARK = "Add a question", "Show the paper", "Show the answer key", "Mark my answers"
ACTIONS = [ADD, PAPER, KEY, MARK]
MINUS = {"No negative marking": 0.0, "Lose 1/4 mark for a wrong answer": 0.25,
         "Lose 1/3 mark for a wrong answer": 1 / 3, "Lose 1/2 mark for a wrong answer": 0.5}


def compute(v: dict, today: date | None = None) -> Result:
    today = today or date.today()
    action = v.get("action") or PAPER
    if action not in ACTIONS:
        fail("Choose what to do.")
    quiz = core.quiz_path(v.get("quiz"), must_exist=action != ADD)
    if action == ADD:
        return add(v, quiz)
    qs = core.load_quiz(quiz)
    if not qs:
        fail(f"{quiz.name} has no questions yet. Choose Add a question first.")
    code = core.paper_code(v.get("code"))
    paper = core.version(qs, code)
    title = core.clean(v.get("title")) or quiz.stem
    total = sum(q.marks for q in qs)
    if action in (PAPER, KEY):
        return Result(items=[("Questions", str(len(qs))), ("Total marks", core.fmt(total)),
                             ("Paper code", str(code) if code else "0 (questions in file order)")],
                      text=core.paper_text(paper, title, code, key=action == KEY),
                      note=("Copy or export this text to print it. " if action == PAPER else
                            "Keep the key away from the students. ") +
                           "Each paper code gives its own fixed order, so mark every paper with the code printed on it.")
    minus = MINUS.get(v.get("minus") or "No negative marking")
    if minus is None:
        fail("Choose the negative marking.")
    answers = core.read_answers(v.get("answers"), paper)
    r = core.mark(paper, answers, minus)
    name = core.clean(v.get("name"))
    note = ""
    if v.get("save"):
        if not name:
            fail("Type the student's name to save the result (or untick Save the result).")
        core.text(name, "Name", max_len=100)
        res = core.results_path(quiz)
        core.append(res, core.RESULT_COLS, [today.isoformat(), name, str(code), core.fmt(round(r["score"], 2)),
                                            core.fmt(r["total"]), f"{r['pct']:.1f}", r["grade"]])
        note = f"Saved to {res}. "
    if r["score"] < 0:
        note += "The score is below zero because of negative marking; the percentage counts it as 0. "
    return Result(items=[("Score", f"{core.fmt(round(r['score'], 2))} out of {core.fmt(r['total'])}"),
                         ("Percent", f"{r['pct']:.1f}%"), ("Grade", r["grade"]),
                         ("Right / wrong / left out", f"{r['right']} / {r['wrong']} / {r['left']}")],
                  columns=["No.", "Your answer", "Correct", "Result", "Marks", "Why"], rows=r["rows"],
                  note=note + "Grades: A1 80%+, A 70%, B 60%, C 50%, D 40%, E 33%, below that F.")


def add(v: dict, quiz) -> Result:
    opts = [o for o in str(v.get("options") or "").splitlines() if o.strip()]
    # "A) Paris" / "b. Lahore" typed in order: drop the letter, the app adds its own
    opts = [re.sub(r"^\s*\(?[A-Fa-f][).:]\s+", "", o) if re.match(rf"^\s*\(?[{core.LETTERS[i]}{core.LETTERS[i].lower()}][).:]\s+", o)
            else o for i, o in enumerate(opts[:6])] + opts[6:]
    if len(opts) > 6:
        fail("A question can have at most six options (A to F).")
    q = core.make_question(v.get("question"), opts, v.get("answer"), v.get("marks"), v.get("explanation"))
    qs = core.load_quiz(quiz)
    if any(core.key(x.text) == core.key(q.text) for x in qs):
        fail("The quiz already has this question. Change the wording to add a new one.")
    if len(qs) >= core.MAX_QUESTIONS:
        fail(f"The quiz already has {core.MAX_QUESTIONS} questions; start a new quiz file.")
    row = [q.text] + [q.options[i] if i < len(q.options) else "" for i in range(6)] + \
          [core.LETTERS[q.answer], core.fmt(q.marks), q.explanation]
    core.append(quiz, core.QUIZ_COLS, row)
    n = len(core.load_quiz(quiz))
    return Result(items=[("Added", q.text[:80]), ("Correct answer", f"{core.LETTERS[q.answer]}) {q.options[q.answer]}"),
                         ("Questions in the quiz", str(n))],
                  note=f"Saved to {quiz}. You can also type questions in Excel: Question, A to F, Answer, Marks, Explanation.")


SPEC = {
    "name": "Quiz Maker (desktop)",
    "tagline": "Make and take quizzes offline",
    "slug": "quiz-maker-desktop",
    "inputs": [
        Input("quiz", "Quiz file", "file", filetypes=core.CSV_TYPES, new_ok=True,
              help="A .csv file. Type a new name to start a new quiz."),
        Input("action", "What to do", "select", ADD, options=ACTIONS),
        Input("question", "Question (to add)", "multiline"),
        Input("options", "Options, one per line (A, B, C ...)", "multiline", "",
              help="2 to 6 options. For true/false write True and False."),
        Input("answer", "Correct option letter", "text", "", help="For example B."),
        Input("marks", "Marks for this question", "text", "1"),
        Input("explanation", "Explanation (optional)", "text", "", help="Shown when the answers are marked."),
        Input("title", "Paper title", "text", "", help="Empty: the file name."),
        Input("code", "Paper code (0 = file order)", "number", "0",
              help="Any other number shuffles questions and options in a fixed way, for versions A, B ..."),
        Input("answers", "Answers to mark", "text", "", help="Letters in order (ACBD, - for left out) or 1A 2C 3B."),
        Input("minus", "Negative marking", "select", "No negative marking", options=list(MINUS)),
        Input("name", "Student name", "text", ""),
        Input("save", "Save the result to '<quiz> results.csv'", "check", False),
    ],
    "button": "Go",
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run
    run(SPEC)
