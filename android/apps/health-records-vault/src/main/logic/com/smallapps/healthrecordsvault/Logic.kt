package com.smallapps.healthrecordsvault

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import java.time.LocalDate
import java.time.temporal.ChronoUnit

/** A result is either a number (value) or a word such as Negative (word). */
data class Record(
    val date: LocalDate, val test: String, val value: Double?, val word: String?, val shown: String,
    val unit: String, val range: Range?, val place: String,
)

/** Reference range from the lab report: low..high, below a limit, above a limit, or an expected word. */
data class Range(val low: Double?, val high: Double?, val lowInclusive: Boolean = true, val highInclusive: Boolean = true, val word: String? = null, val text: String)

val WORDS = listOf("negative", "positive", "normal", "abnormal", "reactive", "non-reactive", "nil", "trace", "detected", "not detected")
private val NUMBER = Regex("""^-?(\d{1,3}(,\d{3})+|\d+)(\.\d+)?$""")
private val NUM = """(\d+(?:\.\d+)?)"""

/** Strict number: "250,000" and "6.8" are fine, "1,5" or "6.8x" are refused (Num.parse alone would read "1,5" as 15). */
fun strictNumber(s: String, label: String): Double {
    if (!NUMBER.matches(s)) fail("$label: \"$s\" is not a number. Write it like 6.8 or 250,000.")
    return Num.parse(s, label, min = -1e9, max = 1e9)
}

fun parseRange(s: String, line: Int): Range? {
    val t = s.trim().replace("≤", "<=").replace("≥", ">=")
    if (t.isEmpty() || t == "-") return null
    Regex("""^$NUM\s*(?:-|to)\s*$NUM$""").matchEntire(t)?.let {
        val lo = it.groupValues[1].toDouble(); val hi = it.groupValues[2].toDouble()
        if (lo > hi) fail("Line $line: the range $t has the low end above the high end.")
        return Range(lo, hi, text = t)
    }
    Regex("""^(<=|<)\s*$NUM$""").matchEntire(t)?.let { return Range(null, it.groupValues[2].toDouble(), highInclusive = it.groupValues[1] == "<=", text = t) }
    Regex("""^(>=|>)\s*$NUM$""").matchEntire(t)?.let { return Range(it.groupValues[2].toDouble(), null, lowInclusive = it.groupValues[1] == ">=", text = t) }
    if (t.lowercase() in WORDS) return Range(null, null, word = t.lowercase(), text = t)
    fail("Line $line: write the normal range like 4.0-5.6, <200, >40 or Negative, with no commas inside it (or leave it empty).")
}

fun parseRecords(text: String?, today: LocalDate): List<Record> {
    val lines = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    if (lines.isEmpty()) fail("Add at least one record, like \"2026-11-02, HbA1c, 6.8, %, 4.0-5.6, Chughtai Lab\".")
    if (lines.size > 500) fail("Keep 500 records or fewer in one list.")
    return lines.mapIndexed { i, line ->
        val n = i + 1
        // The result may contain thousands commas (250,000), so it is read before splitting the rest.
        val m = Regex("""^([^,]+),([^,]+),\s*(-?\d{1,3}(?:,\d{3})+(?:\.\d+)?|[^,]*)(?:,(.*))?$""").matchEntire(line)
            ?: fail("Line $n: write date, test, result, unit, normal range, lab/note, like \"2026-11-02, HbA1c, 6.8, %, 4.0-5.6, Chughtai Lab\".")
        val date = Dates.parse(m.groupValues[1].trim(), "the date on line $n")
        if (date.isAfter(today)) fail("Line $n: the date ${date} is after today.")
        val test = m.groupValues[2].trim()
        if (test.isEmpty()) fail("Line $n: write the test or report name.")
        val raw = m.groupValues[3].trim()
        if (raw.isEmpty()) fail("Line $n: write the result for $test.")
        val rest = m.groupValues[4].split(",").map { it.trim() }
        val unit = rest.getOrElse(0) { "" }
        if (unit.matches(Regex("""\d+"""))) fail("Line $n: the unit \"$unit\" is a number. Write decimals with a dot (1.5), not a comma.")
        val range = parseRange(rest.getOrElse(1) { "" }, n)
        val place = rest.drop(2).joinToString(", ").trim()
        if (raw.lowercase() in WORDS) {
            if (range != null && range.word == null) fail("Line $n: the result is a word ($raw) but the range is a number.")
            Record(date, test, null, raw.lowercase(), raw, unit, range, place)
        } else {
            if (!NUMBER.matches(raw)) fail("Line $n: the result \"$raw\" is not a number or a word like Positive, Negative or Normal.")
            val value = strictNumber(raw, "The result on line $n")
            if (range?.word != null) fail("Line $n: the result is a number but the range is a word.")
            Record(date, test, value, null, raw, unit, range, place)
        }
    }
}

fun flag(r: Record): String {
    val g = r.range ?: return "—"
    if (r.word != null) return if (r.word == g.word) "Normal" else "Differs"
    val x = r.value!!
    if (g.low != null && (x < g.low || (!g.lowInclusive && x == g.low))) return "Low"
    if (g.high != null && (x > g.high || (!g.highInclusive && x == g.high))) return "High"
    return "Normal"
}

private fun key(r: Record) = r.test.lowercase().replace(Regex("\\s+"), " ")

fun buildSpec() = AppSpec(
    title = "Health Records Vault",
    tagline = "Store reports and results offline",
    fields = listOf(
        Field("records", "Records: date, test, result, unit, normal range, lab or note", FieldType.MULTILINE,
            "2025-06-01, Vitamin D, 18, ng/mL, 30-100, Chughtai Lab\n2026-05-20, HbA1c, 6.4, %, 4.0-5.6, Chughtai Lab\n2026-11-02, HbA1c, 6.8, %, 4.0-5.6, Chughtai Lab\n" +
                "2026-11-02, Cholesterol, 190, mg/dL, <200, Chughtai Lab\n2026-11-02, Platelets, 250,000, /uL, 150000-450000, Chughtai Lab\n2026-12-10, Hepatitis C antibody, Negative, , Negative, Excel Labs\n" +
                "2026-12-10, Chest X-ray, Normal, , , Dr. Saima: lungs clear",
            help = "Copy each result from the lab report. Leave unit or range empty with nothing between the commas. Results can be numbers (250,000 is fine) or words like Negative or Normal."),
        Field("search", "Show only records with (test, lab or note)", FieldType.TEXT, ""),
        Field("today", "Today", FieldType.DATE, Dates.today()),
        Field("stale", "Flag tests not repeated for (months)", default = "12"),
    ),
) { v ->
    val today = Dates.parse(v["today"], "Today")
    val all = parseRecords(v["records"], today)
    val staleMonths = Num.parseInt(v["stale"], "Months before a test counts as old", min = 1, max = 120)
    val query = v["search"].orEmpty().trim().lowercase()
    val byTest = all.groupBy { key(it) }.mapValues { (_, l) -> l.sortedBy { it.date } }
    val latest = byTest.values.map { it.last() }.sortedBy { it.test.lowercase() }
    fun change(r: Record): String {
        val list = byTest.getValue(key(r)); val i = list.indexOf(r)
        if (i == 0) return "first"
        val prev = list[i - 1]
        if (r.value == null || prev.value == null) return if (r.word != null && r.word == prev.word) "same" else if (r.word != null && prev.word != null) "was ${prev.shown}" else "—"
        if (!r.unit.equals(prev.unit, ignoreCase = true)) return "unit changed"
        val d = Num.round(r.value - prev.value, 4)
        return if (d == 0.0) "same" else (if (d > 0) "+" else "") + Num.fmtSmart(d, 4)
    }
    fun show(r: Record) = r.shown + if (r.unit.isNotEmpty()) " ${r.unit}" else ""
    val out = latest.filter { flag(it) in listOf("High", "Low", "Differs") }
    val old = latest.filter { ChronoUnit.MONTHS.between(it.date, today) >= staleMonths }
    val newest = all.maxOf { it.date }
    val shown = all.withIndex().sortedWith(compareByDescending<IndexedValue<Record>> { it.value.date }.thenBy { it.index }).map { it.value }
        .filter { query.isEmpty() || listOf(it.test, it.place, it.unit).any { s -> s.lowercase().contains(query) } }
    if (query.isNotEmpty() && shown.isEmpty()) fail("No record matches \"${v["search"]!!.trim()}\". Clear the search box to see everything.")
    Output(
        items = listOf(
            "Out of range (latest result of each test)" to out.joinToString("; ") { "${it.test} ${show(it)} (${flag(it)})" }.ifEmpty { "None" },
            "Records stored" to "${all.size} records of ${byTest.size} tests, ${all.map { it.date }.toSet().size} report days",
            "Newest report" to "${Dates.long(newest)}: " + all.filter { it.date == newest }.joinToString(", ") { it.test },
            "Not repeated for $staleMonths+ months" to old.joinToString("; ") { "${it.test} (last ${it.date}, ${ChronoUnit.MONTHS.between(it.date, today)} months ago)" }.ifEmpty { "None" },
            "Showing" to if (query.isEmpty()) "All ${shown.size} records, newest first" else "${shown.size} records matching \"${v["search"]!!.trim()}\"",
        ),
        columns = listOf("Date", "Test", "Result", "Normal range", "Flag", "Change", "Lab / note"),
        rows = shown.map { listOf(it.date.toString(), it.test, show(it), it.range?.text ?: "—", flag(it), change(it), it.place) },
        note = "Saved only on this phone, inside this app (no cloud, no account). It keeps typed results, not photos or PDFs of reports. Normal ranges are the ones printed on your own lab report; this list does not diagnose, so discuss results with your doctor.",
    )
}
