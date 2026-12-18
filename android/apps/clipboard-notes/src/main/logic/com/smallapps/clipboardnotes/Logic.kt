package com.smallapps.clipboardnotes

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

data class Snippet(val number: Int, val label: String, val body: String) {
    val chars: Int get() = body.length
}

/** Snippets are separated by a line of three dashes. A first line starting with # is the snippet's label. */
fun parseSnippets(text: String?): List<Snippet> {
    val blocks = ArrayList<MutableList<String>>().apply { add(ArrayList()) }
    text.orEmpty().lines().forEach { line -> if (line.trim() == "---") blocks.add(ArrayList()) else blocks.last().add(line) }
    val cleaned = blocks.map { b -> b.dropWhile { it.isBlank() }.dropLastWhile { it.isBlank() } }.filter { it.isNotEmpty() }
    if (cleaned.isEmpty()) fail("Paste something to keep. Put a line with --- between two saved snippets.")
    if (cleaned.size > 300) fail("Keep 300 snippets or fewer; delete ones you no longer need.")
    return cleaned.mapIndexed { i, b ->
        val hasLabel = b.first().trimStart().startsWith("#")
        val label = if (hasLabel) b.first().trim().removePrefix("#").trim() else ""
        val body = (if (hasLabel) b.drop(1) else b).dropWhile { it.isBlank() }.joinToString("\n").trimEnd()
        if (body.isBlank()) fail("Snippet ${i + 1}${if (label.isNotEmpty()) " ($label)" else ""} has a label but no text under it.")
        if (body.length > 20000) fail("Snippet ${i + 1} is longer than 20,000 characters.")
        Snippet(i + 1, label.ifEmpty { preview(body, 30) }, body)
    }
}

fun preview(s: String, n: Int): String {
    val one = s.replace(Regex("\\s+"), " ").trim()
    return if (one.length <= n) one else one.take(n - 1).trimEnd() + "…"
}

/** ISO 13616 check: move the first 4 characters to the end, letters become 10-35, the number mod 97 must be 1. */
fun ibanValid(iban: String): Boolean {
    val s = iban.replace(" ", "").uppercase()
    var rem = 0
    for (c in s.drop(4) + s.take(4)) {
        val d = Character.digit(c, 36)
        if (d < 0) return false
        val part = d.toString()
        for (ch in part) rem = (rem * 10 + (ch - '0')) % 97
    }
    return rem == 1
}

/** What a single-line snippet looks like, with a check where one exists. */
fun kind(body: String): String {
    if (body.contains('\n')) return "Text, ${body.lines().size} lines"
    val t = body.trim()
    val compact = t.replace(Regex("[\\s-]"), "")
    return when {
        Regex("^[A-Za-z]{2}\\d{2}[A-Za-z0-9]{11,30}$").matches(compact) -> {
            val pk = compact.uppercase().startsWith("PK")
            val ok = ibanValid(compact) && (!pk || compact.length == 24)
            // A code from another country that fails the check may simply not be an IBAN (a tracking or order code).
            if (ok) "IBAN, check digits OK" else if (pk) "IBAN, check digits WRONG: re-copy it" else "Code (if it is an IBAN, its check digits are WRONG)"
        }
        Regex("^(\\+92|0092|92|0)3\\d{9}$").matches(compact) -> "Pakistani mobile " + compact.takeLast(10).let { "0${it.take(3)} ${it.drop(3)}" }
        Regex("^\\d{5}-\\d{7}-\\d$").matches(t) -> "CNIC number (format only)"
        Regex("^[^@\\s]+@[^@\\s]+\\.[A-Za-z]{2,}$").matches(t) -> "Email address"
        Regex("^(https?://|www\\.)\\S+$", RegexOption.IGNORE_CASE).matches(t) -> "Web link"
        Regex("^\\d{4,8}$").matches(t) -> "Number or code"
        else -> "Text"
    }
}

fun buildSpec() = AppSpec(
    title = "Clipboard Notes",
    tagline = "Save copied text for later",
    fields = listOf(
        Field("snippets", "Saved snippets (put --- between them)", FieldType.MULTILINE,
            "# Bank IBAN (Standard Chartered)\nPK36 SCBL 0000 0011 2345 6702\n---\n# Plumber Rafiq\n0300-1234567\n---\n# Delivery address\nHouse 12, Street 4\nF-8/3, Islamabad\n---\n" +
                "# Biryani recipe link\nhttps://example.com/biryani\n---\nOrder 4417 delivered to gate 2, ask for Bilal",
            help = "Long-press in this box and choose Paste to keep copied text. Start a snippet with # and a name to label it."),
        Field("pick", "Open snippet number", default = "1"),
        Field("search", "Find snippets with", FieldType.TEXT, ""),
    ),
) { v ->
    val all = parseSnippets(v["snippets"])
    val pick = Num.parseInt(v["pick"], "Snippet number", min = 1, max = all.size)
    val q = v["search"].orEmpty().trim()
    val shown = if (q.isEmpty()) all else all.filter { it.label.contains(q, true) || it.body.contains(q, true) }
    val s = all[pick - 1]
    Output(
        items = listOf(
            "Snippet $pick of ${all.size}" to s.label,
            "Looks like" to kind(s.body),
            "Size" to "${s.chars} characters, ${s.body.split(Regex("\\s+")).count { it.isNotBlank() }} words",
            "Search" to if (q.isEmpty()) "Showing all ${all.size} snippets" else if (shown.isEmpty()) "Nothing has \"$q\"" else "${shown.size} with \"$q\": " + shown.joinToString(", ") { "#${it.number}" },
        ),
        text = s.body,
        columns = listOf("#", "Label", "Looks like", "Characters", "Starts with"),
        rows = shown.map { listOf("${it.number}", it.label, kind(it.body), "${it.chars}", preview(it.body, 28)) },
        note = "Android does not let this app watch the clipboard, so paste text in yourself. To copy just the open snippet, long-press the grey box above and choose Select all, then Copy (the Copy result button copies the whole summary). Saved only on this phone. An IBAN check catches typing mistakes, not a wrong account.",
    )
}
