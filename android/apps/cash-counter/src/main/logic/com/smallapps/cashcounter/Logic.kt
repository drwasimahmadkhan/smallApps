package com.smallapps.cashcounter

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

val DENOMS = listOf(5000, 1000, 500, 100, 75, 50, 20, 10, 5, 2, 1)

data class Count(val rows: List<Triple<Int, Int, Long>>, val total: Long, val notes: Int)

fun countCash(counts: Map<Int, Int>): Count {
    val rows = DENOMS.mapNotNull { d -> counts[d]?.takeIf { it > 0 }?.let { Triple(d, it, d.toLong() * it) } }
    return Count(rows, rows.sumOf { it.third }, rows.sumOf { it.second })
}

private val ONES = listOf("", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve",
    "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen")
private val TENS = listOf("", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety")

private fun under100(n: Int): String = if (n < 20) ONES[n] else TENS[n / 10] + if (n % 10 == 0) "" else "-" + ONES[n % 10]

/** 12,345,678 -> "one crore twenty-three lakh forty-five thousand six hundred seventy-eight" (Pakistani grouping). */
fun words(n: Long): String {
    require(n >= 0)
    if (n == 0L) return "zero"
    val parts = ArrayList<String>()
    val crore = n / 10_000_000
    if (crore > 0) parts += words(crore) + " crore"
    val lakh = (n / 100_000 % 100).toInt(); if (lakh > 0) parts += under100(lakh) + " lakh"
    val thousand = (n / 1000 % 100).toInt(); if (thousand > 0) parts += under100(thousand) + " thousand"
    val hundred = (n / 100 % 10).toInt(); if (hundred > 0) parts += ONES[hundred] + " hundred"
    val rest = (n % 100).toInt(); if (rest > 0) parts += under100(rest)
    return parts.joinToString(" ")
}

fun buildSpec() = AppSpec(
    title = "Cash Counter",
    tagline = "Count notes by denomination",
    fields = DENOMS.map { Field("d$it", "Rs ${Num.fmtSmart(it.toDouble())} × how many", default = if (it == 5000) "2" else if (it == 1000) "7" else if (it == 100) "13" else "") } +
        Field("expected", "Expected total (optional)", default = ""),
) { v ->
    val counts = DENOMS.associateWith { d -> Num.parseInt(v["d$d"]?.ifBlank { "0" }, "Rs $d count", min = 0, max = 1_000_000) }
    val c = countCash(counts)
    val items = mutableListOf("Total" to "Rs " + Num.fmtSmart(c.total.toDouble()),
        "In words" to "Rupees ${words(c.total)} only".replaceFirstChar { it.uppercase() },
        "Notes and coins" to c.notes.toString())
    v["expected"]?.takeIf { it.isNotBlank() }?.let { Num.parse(it, "Expected total", min = 0.0, max = 1e13) }?.let { e ->
        val diff = c.total - e
        items += "Compared with expected" to when {
            Math.abs(diff) < 0.005 -> "Matches"
            diff > 0 -> "Rs ${Num.fmtSmart(diff)} extra"
            else -> "Rs ${Num.fmtSmart(-diff)} short"
        }
    }
    Output(items = items, columns = listOf("Note", "Count", "Amount"), rows = c.rows.map { listOf("Rs ${Num.fmtSmart(it.first.toDouble())}", Num.fmtSmart(it.second.toDouble()), Num.fmtSmart(it.third.toDouble())) },
        note = "Leave a box empty for none. Rs 10 notes and coins go in the same box. Words use lakh and crore, as on Pakistani cheques and slips.")
}
