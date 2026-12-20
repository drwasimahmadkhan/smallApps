package com.smallapps.attendancecalculatormobile

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

data class Attendance(val pct: Double, val needToAttend: Int, val canMiss: Int)

/** Classes needed in a row to reach target, or how many can be missed while staying at target. */
fun attendance(attended: Int, held: Int, targetPct: Double): Attendance {
    if (attended > held) fail("Attended classes cannot be more than classes held.")
    val t = targetPct / 100
    val pct = if (held == 0) 0.0 else attended * 100.0 / held
    if (t >= 1.0 && attended < held) return Attendance(pct, Int.MAX_VALUE, 0)
    val need = if (attended >= t * held) 0 else {
        val raw = (t * held - attended) / (1 - t)
        val nearest = Math.rint(raw)
        val rounded = if (Math.abs(raw - nearest) <= 1e-9 * maxOf(1.0, Math.abs(raw))) nearest else Math.ceil(raw)
        when { rounded > 100000.0 -> 100001; else -> rounded.toInt() }
    }
    val miss = if (t == 0.0) Int.MAX_VALUE else maxOf(0, Math.floor(attended / t - held + 1e-9).toInt())
    return Attendance(pct, need, miss)
}

fun buildSpec() = AppSpec(
    title = "Attendance Calculator (mobile)",
    tagline = "Classes needed for target",
    fields = listOf(
        Field("attended", "Classes attended", default = "42"),
        Field("held", "Classes held so far", default = "60"),
        Field("target", "Required attendance (%)", default = "75"),
        Field("left", "Classes still to be held this term (optional)", default = ""),
    ),
) { v ->
    val attended = Num.parseInt(v["attended"], "Classes attended", min = 0, max = 100000)
    val held = Num.parseInt(v["held"], "Classes held", min = 0, max = 100000)
    val target = Num.parse(v["target"], "Required attendance", min = 1.0, max = 100.0)
    val a = attendance(attended, held, target)
    val left = v["left"]?.takeIf { it.isNotBlank() }?.let { Num.parseInt(it, "Classes still to be held", min = 0, max = 100000) }
    Output(
        items = listOf(
            "Current attendance" to if (held == 0) "No classes held yet" else Num.pct(a.pct),
            "Attend in a row to reach target" to when {
                a.needToAttend == Int.MAX_VALUE -> "Not possible"
                a.needToAttend > 100000 -> "Over 100,000 classes: not realistic"
                else -> a.needToAttend.toString()
            },
            "Classes you can still miss" to if (a.canMiss == Int.MAX_VALUE) "Any number" else a.canMiss.toString(),
        ) + (left?.let { l ->
            val total = held + l
            val mustAttend = maxOf(0, Math.ceil(target / 100 * total - attended - 1e-9).toInt())
            listOf("Best possible by term end" to if (total == 0) "—" else Num.pct((attended + l) * 100.0 / total),
                "Of the $l classes left, attend at least" to if (mustAttend > l) "Not possible ($mustAttend needed)" else "$mustAttend",
                "Of the $l classes left, you can miss" to if (mustAttend > l) "None, and the target is still out of reach" else "${l - mustAttend}")
        } ?: emptyList()),
    )
}
