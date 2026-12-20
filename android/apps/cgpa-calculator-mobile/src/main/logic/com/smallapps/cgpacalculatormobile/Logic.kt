package com.smallapps.cgpacalculatormobile

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import kotlin.math.ceil

data class Semester(val gpa: Double, val credits: Double)
data class Cgpa(val cgpa: Double, val credits: Double, val semesters: List<Semester> = emptyList())

/** Lines "GPA credits" (or "GPA, credits") per semester, on the 4.0 scale. */
fun cgpa(text: String): Cgpa {
    val sems = text.lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val p = line.split(Regex("""[,\s]+""")).filter { it.isNotBlank() }
        if (p.size != 2) fail("Line ${i + 1}: write the semester GPA and its credit hours, like \"3.4 18\". Use a point for decimals.")
        Semester(Num.parse(p[0], "the GPA on line ${i + 1}", min = 0.0, max = 4.0),
            Num.parse(p[1], "the credit hours on line ${i + 1}", positive = true, max = 40.0))
    }
    if (sems.isEmpty()) fail("Add at least one semester.")
    val cr = sems.sumOf { it.credits }
    return Cgpa(sems.sumOf { it.gpa * it.credits } / cr, cr, sems)
}

/** GPA needed in the next semester to reach a target CGPA (exact, not rounded). */
fun neededGpa(current: Cgpa, nextCredits: Double, target: Double): Double =
    (target * (current.credits + nextCredits) - current.cgpa * current.credits) / nextCredits

/** Rounded up to 2 decimals, so getting the shown GPA really reaches the target (3.8944 -> 3.90). */
fun roundUp2(x: Double) = ceil(x * 100 - 1e-7) / 100

fun buildSpec() = AppSpec(
    title = "CGPA Calculator (mobile)",
    tagline = "Cumulative GPA",
    fields = listOf(
        Field("sems", "Semesters: GPA and credit hours (one per line)", FieldType.MULTILINE, "3.2 18\n3.5 17\n3.8 18",
            help = "4.0 scale, as used by HEC-recognised universities in Pakistan."),
        Field("target", "Target CGPA (optional)", default = "3.6"),
        Field("next", "Credit hours next semester", default = "18"),
    ),
) { v ->
    val c = cgpa(v["sems"] ?: "")
    val items = mutableListOf("CGPA" to Num.fmt(c.cgpa), "Total credit hours" to Num.fmtSmart(c.credits),
        "Grade points earned" to Num.fmtSmart(Num.round(c.cgpa * c.credits, 2)))
    val target = v["target"]?.takeIf { it.isNotBlank() }?.let { Num.parse(it, "the target CGPA", min = 0.0, max = 4.0) }
    if (target != null && target > 0) {
        val next = Num.parse(v["next"], "the next semester's credit hours", positive = true, max = 40.0)
        items += "Best CGPA after next semester (4.00 GPA)" to Num.fmt((c.cgpa * c.credits + 4.0 * next) / (c.credits + next))
        val need = neededGpa(c, next, target)
        items += "GPA needed next semester for ${Num.fmtSmart(target)}" to when {
            need <= 1e-9 -> "Reached even with a 0 GPA"
            need > 4 + 1e-9 -> "Not possible in one semester (needs ${Num.fmt(roundUp2(need))})"
            else -> "At least ${Num.fmt(roundUp2(need))}"
        }
    }
    var pts = 0.0; var cr = 0.0
    Output(
        items = items,
        columns = listOf("Semester", "GPA", "Credits", "CGPA so far"),
        rows = c.semesters.mapIndexed { i, s ->
            pts += s.gpa * s.credits; cr += s.credits
            listOf("${i + 1}", Num.fmt(s.gpa), Num.fmtSmart(s.credits), Num.fmt(pts / cr))
        },
        note = "CGPA is weighted by credit hours. The GPA needed is rounded up, so scoring it does reach the target.",
    )
}
