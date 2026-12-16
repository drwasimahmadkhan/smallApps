package com.smallapps.cgpacalculatormobile

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

data class Cgpa(val cgpa: Double, val credits: Double)

/** Lines "GPA credits" per semester. */
fun cgpa(text: String): Cgpa {
    var pts = 0.0
    var cr = 0.0
    text.lines().map { it.trim() }.filter { it.isNotEmpty() }.forEachIndexed { i, line ->
        val p = line.split(Regex("""[,\s]+""")).filter { it.isNotBlank() }
        if (p.size != 2) fail("Line ${i + 1}: write semester GPA and credit hours, e.g. \"3.4 18\".")
        val g = p[0].toDoubleOrNull()?.takeIf { it in 0.0..4.0 } ?: fail("Line ${i + 1}: GPA must be between 0 and 4.")
        val c = p[1].toDoubleOrNull()?.takeIf { it > 0 && it <= 40 } ?: fail("Line ${i + 1}: credit hours must be between 0 and 40.")
        pts += g * c
        cr += c
    }
    if (cr == 0.0) fail("Add at least one semester.")
    return Cgpa(pts / cr, cr)
}

/** GPA needed in the next semester to reach a target CGPA. */
fun neededGpa(current: Cgpa, nextCredits: Double, target: Double): Double =
    (target * (current.credits + nextCredits) - current.cgpa * current.credits) / nextCredits

fun buildSpec() = AppSpec(
    title = "CGPA Calculator (mobile)",
    tagline = "Cumulative GPA",
    fields = listOf(
        Field("sems", "Semesters: GPA and credit hours (one per line)", FieldType.MULTILINE, "3.2 18\n3.5 17\n3.8 18"),
        Field("target", "Target CGPA (optional)", default = "3.6"),
        Field("next", "Credit hours next semester", default = "18"),
    ),
) { v ->
    val c = cgpa(v["sems"] ?: "")
    val items = mutableListOf("CGPA" to Num.fmt(c.cgpa), "Total credit hours" to Num.fmtSmart(c.credits))
    val target = v["target"]?.takeIf { it.isNotBlank() }?.let { Num.parse(it, "Target CGPA", min = 0.0, max = 4.0) }
    if (target != null && target > 0) {
        val next = Num.parse(v["next"], "Next semester credit hours", positive = true, max = 40.0)
        items += "Best CGPA after next semester" to Num.fmt((c.cgpa * c.credits + 4.0 * next) / (c.credits + next))
        val need = neededGpa(c, next, target)
        items += "GPA needed next semester for ${Num.fmtSmart(target)}" to when {
            need <= 0 -> "Reached even with a 0 GPA"
            need > 4 -> "Not possible in one semester (needs ${Num.fmt(need)})"
            else -> Num.fmt(need)
        }
    }
    Output(items = items)
}
