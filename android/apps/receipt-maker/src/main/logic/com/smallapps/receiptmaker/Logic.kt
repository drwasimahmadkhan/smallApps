package com.smallapps.receiptmaker

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

private val ONES = listOf("", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten", "Eleven", "Twelve",
    "Thirteen", "Fourteen", "Fifteen", "Sixteen", "Seventeen", "Eighteen", "Nineteen")
private val TENS = listOf("", "", "Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy", "Eighty", "Ninety")

private fun under100(n: Int) = if (n < 20) ONES[n] else (TENS[n / 10] + " " + ONES[n % 10]).trim()
private fun under1000(n: Int) = listOf(if (n >= 100) ONES[n / 100] + " Hundred" else "", under100(n % 100)).filter { it.isNotEmpty() }.joinToString(" ")

/** Pakistani style: 12,345,678 -> "One Crore Twenty Three Lakh Forty Five Thousand Six Hundred Seventy Eight". */
fun words(n: Long): String {
    require(n >= 0)
    if (n == 0L) return "Zero"
    val crore = n / 10_000_000; val lakh = (n / 100_000 % 100).toInt(); val thousand = (n / 1000 % 100).toInt(); val rest = (n % 1000).toInt()
    return listOf(if (crore > 0) words(crore) + " Crore" else "", if (lakh > 0) under100(lakh) + " Lakh" else "",
        if (thousand > 0) under100(thousand) + " Thousand" else "", under1000(rest)).filter { it.isNotEmpty() }.joinToString(" ")
}

/** "Rupees Twelve Thousand Five Hundred and Fifty Paisa only". */
fun rupeesInWords(amount: Double): String {
    val paisa = Math.round(amount * 100)
    val rs = paisa / 100; val ps = (paisa % 100).toInt()
    return "Rupees " + words(rs) + (if (ps > 0) " and ${under100(ps)} Paisa" else "") + " only"
}

fun money(x: Double): String = if (Math.abs(x - Math.rint(x)) < 0.005) Num.fmt(x, 0) else Num.fmt(x, 2)

fun buildSpec() = AppSpec(
    title = "Receipt Maker",
    tagline = "Share receipts",
    fields = listOf(
        Field("business", "Your business or name", FieldType.TEXT, "Bismillah Cloth House"),
        Field("payer", "Received from", FieldType.TEXT, "Mr. Kashif Mehmood"),
        Field("amount", "Amount received", default = "125000"),
        Field("purpose", "For", FieldType.TEXT, "Wedding cloth order #57"),
        Field("method", "Paid by", FieldType.SELECT, "Bank transfer", listOf("Cash", "Bank transfer", "Cheque", "JazzCash", "Easypaisa", "Card")),
        Field("ref", "Cheque or transaction no. (optional)", FieldType.TEXT, "IBFT 448812"),
        Field("number", "Receipt number", FieldType.TEXT, "R-0101"),
        Field("date", "Date", FieldType.DATE, Dates.today()),
        Field("bill", "Whole bill (optional)", default = "200000"),
        Field("before", "Paid before this (optional)", default = "50000"),
    ),
) { v ->
    val payer = v["payer"].orEmpty().trim().ifEmpty { fail("Write who paid you.") }
    val amount = Num.round(Num.parse(v["amount"], "Amount", positive = true, max = 1e10), 2)
    val date = Dates.parse(v["date"], "the receipt date")
    val bill = v["bill"]?.takeIf { it.isNotBlank() }?.let { Num.parse(it, "Whole bill", positive = true, max = 1e11) }
    val before = v["before"]?.takeIf { it.isNotBlank() }?.let { Num.parse(it, "Paid before", min = 0.0, max = 1e11) } ?: 0.0
    if (bill == null && before > 0) fail("Enter the whole bill to use \"Paid before\".")
    if (bill != null && before > bill) fail("Paid before is more than the whole bill.")
    val balance = bill?.let { Num.round(it - before - amount, 2) }
    val inWords = rupeesInWords(amount)
    val method = v["method"].orEmpty().ifEmpty { "Cash" }
    val no = v["number"].orEmpty().trim()
    val text = buildString {
        append("RECEIPT").append(if (no.isNotEmpty()) " $no" else "").append('\n')
        v["business"]?.trim()?.takeIf { it.isNotEmpty() }?.let { append(it).append('\n') }
        append("Date: ").append(Dates.long(date)).append("\n\n")
        append("Received with thanks from ").append(payer).append(" the sum of Rs ").append(money(amount)).append(" (").append(inWords).append(")")
        v["purpose"]?.trim()?.takeIf { it.isNotEmpty() }?.let { append(" for ").append(it) }
        append(", by ").append(method)
        v["ref"]?.trim()?.takeIf { it.isNotEmpty() }?.let { append(" (").append(it).append(")") }
        append(".")
        if (bill != null) {
            append("\n\nWhole bill: Rs ").append(money(bill))
            if (before > 0) append("\nPaid before: Rs ").append(money(before))
            append("\nThis payment: Rs ").append(money(amount))
            append(if (balance!! >= 0) "\nBalance: Rs ${money(balance)}" else "\nPaid extra: Rs ${money(-balance)}")
        }
    }
    Output(
        items = listOf("Amount received" to "Rs ${money(amount)}", "In words" to inWords,
            (if (balance != null && balance < 0) "Paid extra" else "Balance left") to (balance?.let { if (it == 0.0) "Fully paid" else "Rs ${money(Math.abs(it))}" } ?: "—"),
            "Receipt" to (no.ifEmpty { "No number" } + ", " + date)),
        text = text,
        note = "Tap Copy result and paste the receipt into WhatsApp or SMS. Keep your own copy of every receipt number you give.",
    )
}
