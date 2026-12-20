package com.smallapps.quotationmakermobile

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.Rows
import com.smallapps.common.fail
import java.time.LocalDate
import java.time.format.DateTimeFormatter
import java.util.Locale
import kotlin.math.roundToLong

data class Line(val item: String, val qty: Double, val rate: Double) {
    /** Each line is rounded to whole rupees so the printed quote adds up. */
    val amount: Long get() = Math.round(qty * rate)
}

/** Lines like "Sliding door 6x7 ft, 1, 64000": description, quantity, rate. */
fun parseLines(text: String?): List<Line> {
    val out = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val p = Rows.fields(line, 3)
        if (p.size != 3 || p[0].isEmpty()) fail("Item line ${i + 1}: write description, quantity, rate, like \"Sliding door 6x7 ft, 1, 64000\".")
        Line(p[0], Num.parse(p[1], "Quantity on item line ${i + 1}", positive = true, max = 1e6), Num.parse(p[2], "Rate on item line ${i + 1}", min = 0.0, max = 1e9))
    }
    if (out.isEmpty()) fail("Add at least one item to quote.")
    return out
}

private val ones = listOf("", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve",
    "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen")
private val tens = listOf("", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety")

private fun below100(n: Int): String = if (n < 20) ones[n] else tens[n / 10] + if (n % 10 > 0) "-" + ones[n % 10] else ""

/** Whole rupees in words, Pakistani style: 137001 -> "one lakh thirty-seven thousand one". */
fun inWords(n: Long): String {
    if (n < 0 || n >= 10_000_000_000L) fail("The amount is too large to write in words.")
    if (n == 0L) return "zero"
    val parts = mutableListOf<String>()
    val crore = n / 10_000_000
    if (crore > 0) parts += inWords(crore) + " crore"
    val lakh = (n / 100_000 % 100).toInt(); if (lakh > 0) parts += below100(lakh) + " lakh"
    val thousand = (n / 1000 % 100).toInt(); if (thousand > 0) parts += below100(thousand) + " thousand"
    val hundred = (n / 100 % 10).toInt(); if (hundred > 0) parts += ones[hundred] + " hundred"
    val rest = (n % 100).toInt(); if (rest > 0) parts += below100(rest)
    return parts.joinToString(" ")
}

private val longDate = DateTimeFormatter.ofPattern("d MMMM yyyy", Locale.US)
private fun rs(n: Long) = "Rs " + Num.fmt(n.toDouble(), 0)

data class Quote(val subtotal: Long, val discount: Long, val tax: Long, val delivery: Long, val total: Long, val validUntil: LocalDate)

fun quote(lines: List<Line>, discountPct: Double, taxPct: Double, delivery: Double, date: LocalDate, validDays: Int): Quote {
    val sub = lines.sumOf { it.amount }
    val disc = Math.round(sub * discountPct / 100)
    val tax = Math.round((sub - disc) * taxPct / 100)
    val del = delivery.roundToLong()
    val total = sub - disc + tax + del
    if (total >= 10_000_000_000L) fail("The total is over Rs 1,000 crore. Check the quantities and rates.")
    return Quote(sub, disc, tax, del, total, date.plusDays(validDays.toLong()))
}

fun buildSpec() = AppSpec(
    title = "Quotation Maker (mobile)",
    tagline = "Share quotes as PDF",
    fields = listOf(
        Field("business", "Your business name", FieldType.TEXT, "Al-Noor Aluminium & Glass"),
        Field("customer", "Customer", FieldType.TEXT, "Mr. Tariq Mehmood"),
        Field("items", "Items: description, quantity, rate", FieldType.MULTILINE,
            "Aluminium window 4x4 ft, 3, 18500\nSliding door 6x7 ft, 1, 64000\nGlass 5 mm (per sq ft), 48, 210\nFitting and labour, 1, 12000"),
        Field("discount", "Discount (%)", default = "5"),
        Field("tax", "Sales tax (%)", default = "0", help = "Enter your own rate if you charge sales tax; leave 0 if you do not."),
        Field("delivery", "Delivery or other charges (not taxed)", default = "2500"),
        Field("date", "Quote date", FieldType.DATE, Dates.today()),
        Field("valid", "Valid for (days)", default = "15"),
        Field("terms", "Terms (optional)", FieldType.TEXT, "50% advance, balance on fitting."),
    ),
) { v ->
    val business = v["business"]?.trim().orEmpty().ifEmpty { fail("Enter your business name.") }
    val customer = v["customer"]?.trim().orEmpty().ifEmpty { fail("Enter the customer's name.") }
    val lines = parseLines(v["items"])
    val q = quote(lines, Num.parse(v["discount"], "Discount", min = 0.0, max = 100.0), Num.parse(v["tax"], "Sales tax", min = 0.0, max = 100.0),
        Num.parse(v["delivery"], "Delivery charges", min = 0.0, max = 1e9), Dates.parse(v["date"], "the quote date"), Num.parseInt(v["valid"], "Valid for", min = 1, max = 365))
    val disc = Num.fmtSmart(Num.parse(v["discount"], "Discount"))
    val tax = Num.fmtSmart(Num.parse(v["tax"], "Sales tax"))
    val words = "Rupees " + inWords(q.total) + " only"
    val text = buildString {
        append("QUOTATION\n").append(business).append("\n\nTo: ").append(customer)
        append("\nDate: ").append(Dates.parse(v["date"], "the quote date").format(longDate)).append("\nValid until: ").append(q.validUntil.format(longDate)).append("\n\n")
        lines.forEachIndexed { i, l -> append("${i + 1}. ${l.item}\n   ${Num.fmtSmart(l.qty)} x ${Num.fmtSmart(l.rate, 2)} = ${Num.fmt(l.amount.toDouble(), 0)}\n") }
        append("\nSubtotal: ").append(rs(q.subtotal)).append('\n')
        if (q.discount > 0) append("Discount $disc%: -").append(rs(q.discount)).append('\n')
        if (q.tax > 0) append("Sales tax $tax%: ").append(rs(q.tax)).append('\n')
        if (q.delivery > 0) append("Delivery and other charges: ").append(rs(q.delivery)).append('\n')
        append("TOTAL: ").append(rs(q.total)).append('\n').append(words.replaceFirstChar { it.uppercase() })
        v["terms"]?.trim()?.takeIf { it.isNotEmpty() }?.let { append("\n\nTerms: ").append(it) }
    }
    Output(
        items = listOf("Grand total" to rs(q.total), "Discount given" to rs(q.discount), "Valid until" to q.validUntil.format(longDate)),
        text = text,
        note = "This app cannot make a PDF or open the share menu. Tap Copy result and paste the quote into WhatsApp, SMS or email, " +
            "and print it from there if you need paper. Line amounts and taxes are rounded to whole rupees.",
    )
}
