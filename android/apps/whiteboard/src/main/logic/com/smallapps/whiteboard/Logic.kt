package com.smallapps.whiteboard

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Output
import com.smallapps.common.fail
import kotlin.math.abs
import kotlin.math.hypot

// ---------- Drawing (the board on the screen) ----------

/** Pens: name and colour. The last one, the eraser, paints the board's white. */
val PENS = listOf("Black" to 0xFF1D2433.toInt(), "Blue" to 0xFF1D4ED8.toInt(), "Red" to 0xFFDC2626.toInt(),
    "Green" to 0xFF15803D.toInt(), "Eraser" to 0xFFFFFFFF.toInt())

/** Points are stored in 1/10,000ths of the board's width, so a drawing keeps its shape when the screen turns. */
const val UNIT = 10_000

/** One stroke: pen number, width in 1/10,000ths of the board's width, and its points as x, y pairs. */
data class Stroke(val pen: Int, val width: Int, val points: List<Pair<Int, Int>>)

/** Most points a board keeps (after simplifying), so saving stays quick. */
const val MAX_POINTS = 30_000

/** Distance from [p] to the straight piece between [a] and [b]: beyond one of its ends, the distance to that end. */
fun distance(p: Pair<Int, Int>, a: Pair<Int, Int>, b: Pair<Int, Int>): Double {
    val dx = (b.first - a.first).toDouble(); val dy = (b.second - a.second).toDouble()
    val px = (p.first - a.first).toDouble(); val py = (p.second - a.second).toDouble()
    val len = hypot(dx, dy)
    val along = if (len == 0.0) 0.0 else (px * dx + py * dy) / len // how far along the piece p lies
    if (along <= 0.0) return hypot(px, py)
    if (along >= len) return hypot(px - dx, py - dy)
    return abs(dy * px - dx * py) / len
}

/**
 * Ramer-Douglas-Peucker: drops points that lie within [epsilon] of the line between the points kept,
 * so a slow, shaky stroke is stored with far fewer points but looks the same.
 */
fun simplify(points: List<Pair<Int, Int>>, epsilon: Double): List<Pair<Int, Int>> {
    if (points.size < 3) return points
    var far = 0; var best = -1.0
    for (i in 1 until points.size - 1) {
        val d = distance(points[i], points.first(), points.last())
        if (d > best) { best = d; far = i }
    }
    if (best <= epsilon) return listOf(points.first(), points.last())
    val left = simplify(points.subList(0, far + 1), epsilon)
    val right = simplify(points.subList(far, points.size), epsilon)
    return left.dropLast(1) + right
}

/**
 * The smooth curve through a stroke: a quadratic piece from each point (the control) to the middle of the
 * next gap (the end), then a straight end to the last point. Returns (control, end) pairs after the first point.
 */
fun smooth(points: List<Pair<Float, Float>>): List<Pair<Pair<Float, Float>, Pair<Float, Float>>> {
    if (points.size < 2) return emptyList()
    val out = ArrayList<Pair<Pair<Float, Float>, Pair<Float, Float>>>()
    for (i in 1 until points.size) {
        val a = points[i - 1]; val b = points[i]
        out += a to ((a.first + b.first) / 2 to (a.second + b.second) / 2)
    }
    out += points.last() to points.last()
    return out
}

/** One line per stroke: "pen width x y x y …". */
fun encode(strokes: List<Stroke>): String =
    strokes.joinToString("\n") { s -> "${s.pen} ${s.width} " + s.points.joinToString(" ") { "${it.first} ${it.second}" } }

/** Reads a saved board back; any damage is refused (the screen then starts a blank board). */
fun decode(text: String?): List<Stroke> {
    val lines = text.orEmpty().lines().filter { it.isNotBlank() }
    var total = 0
    return lines.mapIndexed { i, line ->
        val n = line.trim().split(' ').map { it.toIntOrNull() ?: fail("Saved stroke ${i + 1} is damaged.") }
        if (n.size < 4 || n.size % 2 != 0) fail("Saved stroke ${i + 1} is damaged.")
        if (n[0] !in PENS.indices || n[1] !in 1..2000) fail("Saved stroke ${i + 1} has an unknown pen.")
        val pts = (2 until n.size step 2).map { n[it] to n[it + 1] }
        if (pts.any { it.first !in -UNIT..2 * UNIT || it.second !in -UNIT..10 * UNIT }) fail("Saved stroke ${i + 1} is off the board.")
        total += pts.size
        if (total > MAX_POINTS) fail("The saved board is too big.")
        Stroke(n[0], n[1], pts)
    }
}

// ---------- Notes (the form) ----------

enum class Kind { POINT, OPEN, DONE }

data class Line(val kind: Kind, val text: String, val people: List<String>)

/** "@Sara" at the start of a word; an e-mail address such as ali@gmail.com is not a person. */
private val mention = Regex("""(?<!\S)@([A-Za-z][\w-]*)""")

/** "[ ] Call Ali @Sara" is an open task for Sara, "[x] …" a done one, "- …" or any other line a point. */
fun parseNotes(text: String?): List<Line> {
    val lines = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    if (lines.size > 200) fail("Keep the notes to 200 lines or fewer.")
    return lines.mapIndexed { i, raw ->
        if (raw.length > 300) fail("Line ${i + 1} is over 300 characters. Split it into shorter lines.")
        val low = raw.lowercase()
        val (kind, body) = when {
            low.startsWith("[ ]") || low.startsWith("[]") -> Kind.OPEN to raw.substringAfter(']')
            low.startsWith("[x]") -> Kind.DONE to raw.substring(3)
            raw.startsWith("- ") || raw.startsWith("* ") || raw.startsWith("• ") -> Kind.POINT to raw.substring(2)
            else -> Kind.POINT to raw
        }
        val t = body.trim()
        if (t.isEmpty()) fail("Line ${i + 1} has a mark but no words.")
        Line(kind, t, mention.findAll(t).map { it.groupValues[1] }.distinct().toList())
    }
}

val STYLES = listOf("Numbered", "Bullets", "Plain lines")

/** The notes as a message to share: title and date, then each line, then a task count. */
fun shareText(title: String, date: String, lines: List<Line>, style: String): String {
    val body = lines.mapIndexed { i, l ->
        val mark = when (l.kind) { Kind.OPEN -> "[ ] "; Kind.DONE -> "[x] "; Kind.POINT -> "" }
        val lead = when (style) { "Numbered" -> "${i + 1}. "; "Bullets" -> "• "; else -> "" }
        lead + mark + l.text
    }
    val tasks = lines.count { it.kind != Kind.POINT }
    val head = listOf(title, date).filter { it.isNotBlank() }.joinToString(" — ")
    return (listOf(head, "") + body + if (tasks > 0) listOf("", "Tasks: ${lines.count { it.kind == Kind.DONE }} of $tasks done") else emptyList())
        .joinToString("\n").trim()
}

fun buildSpec() = AppSpec(
    title = "Whiteboard",
    tagline = "Draw and share notes",
    fields = listOf(
        Field("title", "Title", FieldType.TEXT, "Team meeting"),
        Field("date", "Date", FieldType.DATE, Dates.today()),
        Field("notes", "Notes: [ ] task, [x] done task, - point; @Name for who does it", FieldType.MULTILINE,
            "Budget for January agreed: Rs 2,50,000\n[x] Book hall for the annual dinner @Sara\n[ ] Send quotation to Ali Traders @Usman\n[ ] Fix the office printer @Bilal\n- Next meeting on Monday at 10\n[ ] Collect uniform sizes from staff @Sara"),
        Field("style", "Share as", FieldType.SELECT, STYLES[0], STYLES),
    ),
) { v ->
    val title = v["title"].orEmpty().trim()
    if (title.length > 80) fail("Keep the title under 80 characters.")
    val dateText = v["date"].orEmpty().trim().let { if (it.isEmpty()) "" else Dates.long(Dates.parse(it, "the date")) }
    val lines = parseNotes(v["notes"])
    if (lines.isEmpty()) fail("Write at least one line of notes, like \"[ ] Call the plumber @Ali\".")
    val tasks = lines.filter { it.kind != Kind.POINT }
    val open = tasks.filter { it.kind == Kind.OPEN }
    val people = tasks.flatMap { it.people }.distinctBy { it.lowercase() }
    val words = lines.sumOf { l -> l.text.split(Regex("\\s+")).count { it.isNotEmpty() } }
    Output(
        items = listOf(
            "Tasks done" to if (tasks.isEmpty()) "No tasks (start a line with [ ] to add one)" else "${tasks.size - open.size} of ${tasks.size}",
            "Still open" to open.joinToString("; ") { it.text }.ifEmpty { "Nothing" },
            "Points" to "${lines.count { it.kind == Kind.POINT }}",
            "Size" to "${lines.size} lines, $words words",
        ),
        text = shareText(title, dateText, lines, v["style"] ?: STYLES[0]),
        columns = if (people.isEmpty()) emptyList() else listOf("Person", "Open", "Done"),
        rows = people.map { p ->
            fun has(l: Line) = l.people.any { it.equals(p, ignoreCase = true) }
            listOf(p, "${open.count { has(it) }}", "${tasks.count { it.kind == Kind.DONE && has(it) }}")
        },
        note = "Share notes (above) sends the text in the grey box; Copy result copies it too. Share drawing saves the board as a picture in your Pictures and opens the share menu; on Android 9 and older this app has no storage permission, so take a screenshot instead.",
    )
}
