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

fun buildSpec() = AppSpec(
    title = "Cash Counter",
    tagline = "Count notes by denomination",
    fields = DENOMS.map { Field("d$it", "Rs $it × how many", default = if (it == 5000) "2" else if (it == 1000) "7" else if (it == 100) "13" else "") } +
        Field("expected", "Expected total (optional)", default = ""),
) { v ->
    val counts = DENOMS.associateWith { d -> Num.parseInt(v["d$d"]?.ifBlank { "0" }, "Rs $d count", min = 0, max = 1_000_000) }
    val c = countCash(counts)
    val items = mutableListOf("Total" to "Rs " + Num.fmtSmart(c.total.toDouble()), "Notes and coins" to c.notes.toString())
    v["expected"]?.takeIf { it.isNotBlank() }?.let { Num.parse(it, "Expected total", min = 0.0, max = 1e13) }?.let { e ->
        val diff = c.total - e
        items += "Compared with expected" to when {
            Math.abs(diff) < 0.005 -> "Matches"
            diff > 0 -> "Rs ${Num.fmtSmart(diff)} extra"
            else -> "Rs ${Num.fmtSmart(-diff)} short"
        }
    }
    Output(items = items, columns = listOf("Note", "Count", "Amount"), rows = c.rows.map { listOf("Rs ${it.first}", it.second.toString(), Num.fmtSmart(it.third.toDouble())) })
}
