"""Question Paper Generator — papers drawn at random from your question bank, as PDF or Word, with an MCQ key."""
import core
from smallapps_win.spec import Input


def compute(v: dict):
    return core.run(v)


SPEC = {
    "slug": "question-paper-generator",
    "name": "Question Paper Generator",
    "tagline": "Random papers from a question bank",
    "button": "Make papers",
    "inputs": [
        Input("bank", "Question bank (.txt or .csv)", "file", filetypes=core.BANK_TYPES,
              help="One question per line: Chapter | Type | Marks | Question, then | options for an MCQ "
                   "(put * before the right one)"),
        Input("plan", "Paper plan", "multiline",
              value="Q1. Choose the correct answer | MCQ | 1 | 10\nQ2. Write short answers | Short | 2 | 6 of 9\n"
                    "Q3. Answer in detail | Long | 5 | 2 of 3",
              help="One section per line: Heading | Type | Marks each | How many (or 6 of 9) | Chapters (optional)"),
        Input("title", "Paper title", value="Class 9 Physics - First Term"),
        Input("school", "School name"),
        Input("time", "Time allowed", value="2 hours"),
        Input("sets", "Number of sets", "number", value="1", help="1 to 6; sets A, B, C... get different questions"),
        Input("seed", "Paper number", value="1", help="The same number gives the same papers again"),
        Input("shuffle", "Shuffle MCQ options", "check", value=True),
        Input("format", "Format", "select", value=core.FORMATS[0], options=core.FORMATS,
              help="PDF has English letters only; Word (.docx) also shows Urdu"),
        Input("folder", "Save in folder", "folder", help="Empty = next to the question bank. Nothing is overwritten"),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
