package com.smallapps.staffattendance

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

/** Lines like "Imran: PPPAPPLPPPPH" with one letter per day: P present, A absent, L leave, H half day, O off. */
fun parseAttendance(text: String?): List<Pair<String, String>> {
    val out = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val k = line.indexOf(':')
        if (k <= 0) fail("Line ${i + 1}: write name: then one letter a day, like \"Imran: PPPAP\".")
        val marks = line.substring(k + 1).replace(" ", "").uppercase()
        if (marks.isEmpty() || marks.any { it !in "PALHO" }) fail("Line ${i + 1}: use only P, A, L, H or O for each day.")
        if (marks.length > 31) fail("Line ${i + 1}: more than 31 days.")
        line.substring(0, k).trim() to marks
    }
    if (out.isEmpty()) fail("Add at least one staff member.")
    return out
}

fun buildSpec() = AppSpec(
    title = "Staff Attendance",
    tagline = "Staff present and absent",
    fields = listOf(
        Field("list", "Name: one letter per day (P A L H O)", FieldType.MULTILINE,
            "Imran: PPPPPOPPAPPPOPP\nShazia: PPHPPOPPPPPPOPP\nAkbar: PAAPPOPLLPPPOPA\nTariq: PPPPPOPPPPPPOPP"),
        Field("alert", "Flag below attendance of (%)", default = "85"),
    ),
) { v ->
    val list = parseAttendance(v["list"]); val alert = Num.parse(v["alert"], "Alert level", min = 0.0, max = 100.0)
    val rows = list.map { (n, m) ->
        val p = m.count { it == 'P' } + 0.5 * m.count { it == 'H' }
        val work = m.count { it != 'O' }
        val pct = if (work > 0) p / work * 100 else 100.0
        listOf(n, Num.fmtSmart(p, 1), "${m.count { it == 'A' }}", "${m.count { it == 'L' }}", Num.pct(pct, 0), if (pct < alert) "Check" else "OK")
    }
    val work = list.sumOf { (_, m) -> m.count { it != 'O' } }
    val present = list.sumOf { (_, m) -> m.count { it == 'P' } + 0.5 * m.count { it == 'H' } }
    Output(
        items = listOf("Overall attendance" to Num.pct(if (work > 0) present / work * 100 else 100.0, 1), "Absent days" to "${list.sumOf { (_, m) -> m.count { it == 'A' } }}",
            "Leave days" to "${list.sumOf { (_, m) -> m.count { it == 'L' } }}", "Below ${Num.fmtSmart(alert)}%" to rows.filter { it[5] == "Check" }.joinToString(", ") { it[0] }.ifEmpty { "Nobody" }),
        columns = listOf("Name", "Present", "Absent", "Leave", "Rate", ""), rows = rows,
        note = "Off days (O) are not counted. A half day (H) counts as half present.",
    )
}
