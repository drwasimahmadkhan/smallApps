"""Bank Reconciliation Helper — match the bank statement to the cash book and list what is left."""
import core
from smallapps_win.spec import Input


def compute(v: dict):
    return core.run(v)


SPEC = {
    "slug": "bank-reconciliation-helper",
    "name": "Bank Reconciliation Helper",
    "tagline": "Match bank statement to book",
    "button": "Reconcile",
    "inputs": [
        Input("bank", "Bank statement (.csv)", "file", filetypes=core.CSV_TYPES,
              help="From the bank's download or Excel. Columns: Date, Description, Cheque no, Debit, Credit, "
                   "Balance (or one signed Amount)"),
        Input("book", "Cash book, bank column (.csv)", "file", filetypes=core.CSV_TYPES,
              help="Your own record. Columns: Date, Description, Cheque no, Receipt, Payment, Balance "
                   "(Debit = receipt, Credit = payment, as in the book)"),
        Input("bank_balance", "Balance as per bank statement (Rs)",
              help="Empty = the last Balance in the statement. Write an overdraft as -5000 or 5000 Dr"),
        Input("book_balance", "Balance as per cash book (Rs)", help="Empty = the last Balance in the cash book"),
        Input("days", "Match entries up to this many days apart", "number", value="7",
              help="Cheques often clear 2 to 5 working days after they are written in the book"),
        Input("view", "Show", "select", value=core.VIEWS[0], options=core.VIEWS),
    ],
    "compute": compute,
}

if __name__ == "__main__":
    from smallapps_win.gui import run

    run(SPEC)
