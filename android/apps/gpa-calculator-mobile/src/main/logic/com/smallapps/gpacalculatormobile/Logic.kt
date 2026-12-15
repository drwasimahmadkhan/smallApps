package com.smallapps.gpacalculatormobile

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

val SCALE = mapOf(
    "A+" to 4.0, "A" to 4.0, "A-" to 3.67, "B+" to 3.33, "B" to 3.0, "B-" to 2.67,
    "C+" to 2.33, "C" to 2.0, "C-" to 1.67, "D+" to 1.33, "D" to 1.0, "F" to 0.0,
)

fun points(grade: String): Double? {
    val g = grade.trim().uppercase()
    return SCALE[g] ?: g.toDoubleOrNull()?.takeIf { it in 0.0..4.0 }
}

data class Gpa(val gpa: Double, val credits: Double)

/** Lines like "Calculus, A-, 3" or "A 3" (course name optional). */
fun gpaFromLines(text: String): Gpa {
    var pts = 0.0
    var cr = 0.0
    text.lines().map { it.trim() }.filter { it.isNotEmpty() }.forEachIndexed { i, line ->
        val parts = line.split(Regex("""[,\t]+|\s+""")).filter { it.isNotBlank() }
        if (parts.size < 2) fail("Line ${i + 1}: write grade and credit hours, e.g. \"Physics, B+, 3\".")
        val credits = parts.last().toDoubleOrNull() ?: fail("Line ${i + 1}: credit hours must be a number.")
        if (credits <= 0 || credits > 30) fail("Line ${i + 1}: credit hours must be between 0 and 30.")
        val p = points(parts[parts.size - 2]) ?: fail("Line ${i + 1}: grade \"${parts[parts.size - 2]}\" is not recognised.")
        pts += p * credits
        cr += credits
    }
    if (cr == 0.0) fail("Add at least one course.")
    return Gpa(pts / cr, cr)
}

fun buildSpec() = AppSpec(
    title = "GPA Calculator (mobile)",
    tagline = "Semester GPA",
    fields = listOf(
        Field(
            "courses", "Courses: name, grade, credit hours (one per line)", FieldType.MULTILINE,
            "Calculus, A, 3\nPhysics, B+, 4\nEnglish, A-, 2",
        ),
    ),
) { v ->
    val g = gpaFromLines(v["courses"] ?: "")
    Output(
        items = listOf("Semester GPA" to Num.fmt(g.gpa), "Credit hours" to Num.fmtSmart(g.credits)),
        note = "Scale: A 4.0, A- 3.67, B+ 3.33, B 3.0, B- 2.67, C+ 2.33, C 2.0, C- 1.67, D+ 1.33, D 1.0, F 0. Grade points (e.g. 3.5) also work.",
    )
}
