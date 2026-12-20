package com.smallapps.passwordfreebookmarks

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Output
import com.smallapps.common.fail

data class Bookmark(val url: String, val host: String, val rest: String, val title: String, val tags: List<String>, val line: Int) {
    /** The site without "www.", for grouping. */
    val site: String get() = host.removePrefix("www.")
    /** Two links are the same page when only http/https, "www.", a trailing slash or a #section differ. */
    val key: String get() = site + rest.substringBefore("#").trimEnd('/')
}

private val URL = Regex("""^(https?)://([^/?#\s]+)([/?#]\S*)?$""", RegexOption.IGNORE_CASE)
private val HOST = Regex("""^(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,24}$|^(\d{1,3}\.){3}\d{1,3}$""")
private val SECRET = Regex("""[?&#](password|passwd|pass|pwd|pin|otp|token|access_token|secret|api_?key|session|sid)=""", RegexOption.IGNORE_CASE)

/** Checks a link and returns it (with https:// added when the scheme was left out), its host and the rest. Refuses links that carry a password or token. */
fun checkUrl(raw: String, n: Int): Triple<String, String, String> {
    var u = raw.trim()
    if (!Regex("""^[a-z][a-z0-9+.-]*://""", RegexOption.IGNORE_CASE).containsMatchIn(u)) {
        if (u.contains(":") && !Regex("""^[^/]+:\d+""").containsMatchIn(u)) fail("Line $n: only web links (http or https) can be saved.")
        u = "https://$u"
    }
    val m = URL.matchEntire(u) ?: fail("Line $n: \"$raw\" is not a web link. Write it like https://www.dawn.com.")
    var host = m.groupValues[2]
    if (host.contains("@")) fail("Line $n: this link has a user name or password in it (before the @). Save the link without it.")
    host = host.lowercase()
    val name = host.substringBefore(":")
    if (!HOST.matches(name) || (name.all { it.isDigit() || it == '.' } && name.split(".").any { it.toInt() > 255 })) fail("Line $n: \"$name\" is not a website address.")
    if (host.contains(":") && host.substringAfter(":").toIntOrNull()?.takeIf { it in 1..65535 } == null) fail("Line $n: the port after \"$name:\" must be a number from 1 to 65535.")
    if (SECRET.containsMatchIn(u)) fail("Line $n: this link carries a password, PIN or token (${SECRET.find(u)!!.groupValues[1]}=). Remove that part: this app keeps links, never passwords.")
    if (u.length > 2000) fail("Line $n: the link is longer than 2,000 characters.")
    return Triple(u, host, m.groupValues[3])
}

/** Lines like "https://www.dawn.com | Dawn news | news pakistan": link, title (optional), tags (optional). */
fun parseBookmarks(text: String?): List<Bookmark> {
    val lines = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    if (lines.isEmpty()) fail("Add a link, like \"https://www.dawn.com | Dawn news | news\".")
    if (lines.size > 3000) fail("Keep to 3,000 links or fewer.")
    return lines.mapIndexed { i, line ->
        val p = line.split("|").map { it.trim() }
        if (p.size > 3) fail("Line ${i + 1}: write link | title | tags, with no extra |.")
        val (url, host, rest) = checkUrl(p[0], i + 1)
        val tags = p.getOrNull(2).orEmpty().split(Regex("""[\s,]+""")).map { it.removePrefix("#").lowercase() }.filter { it.isNotEmpty() }.distinct()
        Bookmark(url, host, rest, p.getOrNull(1)?.takeIf { it.isNotEmpty() } ?: host.removePrefix("www."), tags, i + 1)
    }
}

fun buildSpec() = AppSpec(
    title = "Password-free Bookmarks",
    tagline = "Saved links with tags",
    fields = listOf(
        Field("links", "Links: link | title | tags", FieldType.MULTILINE,
            "https://www.dawn.com | Dawn news | news pakistan\nhttps://fbr.gov.pk/ | FBR, tax filing | tax government\nhttps://www.nadra.gov.pk/ | NADRA | government id\n" +
                "https://iris.fbr.gov.pk | IRIS tax return portal | tax government\nhttps://www.youtube.com/watch?v=abc123 | Chicken karahi recipe | recipes video\n" +
                "https://www.pakwheels.com/used-cars | PakWheels used cars | cars shopping\nwww.daraz.pk | Daraz | shopping\nhttps://dawn.com/ | Dawn | news",
            help = "Title and tags are optional. A link with a password, PIN or token in it is refused."),
        Field("search", "Search titles and links", FieldType.TEXT, ""),
        Field("tag", "Only this tag", FieldType.TEXT, ""),
        Field("sort", "Order", FieldType.SELECT, "As saved", listOf("As saved", "Title A to Z", "By site")),
    ),
) { v ->
    val all = parseBookmarks(v["links"])
    val words = v["search"].orEmpty().lowercase().split(Regex("""\s+""")).filter { it.isNotEmpty() }
    val tag = v["tag"].orEmpty().trim().removePrefix("#").lowercase()
    if (tag.isNotEmpty() && all.none { tag in it.tags }) fail("No link has the tag \"$tag\".")
    val shown = all.filter { b -> (tag.isEmpty() || tag in b.tags) && words.all { w -> w in "${b.title} ${b.url} ${b.tags.joinToString(" ")}".lowercase() } }.let { l ->
        when (v["sort"]) { "Title A to Z" -> l.sortedBy { it.title.lowercase() }; "By site" -> l.sortedWith(compareBy({ it.site }, { it.line })); else -> l }
    }
    val tags = all.flatMap { it.tags }.groupingBy { it }.eachCount().entries.sortedWith(compareBy({ -it.value }, { it.key }))
    val sites = all.groupingBy { it.site }.eachCount().entries.sortedWith(compareBy({ -it.value }, { it.key }))
    val dups = all.groupBy { it.key }.values.filter { it.size > 1 }
    Output(
        items = listOf(
            "Links" to if (shown.size == all.size) "${all.size}" else "${shown.size} of ${all.size}",
            "Tags" to tags.joinToString(", ") { "${it.key} (${it.value})" }.ifEmpty { "None yet" },
            "Most saved site" to (sites.firstOrNull()?.let { "${it.key} (${it.value})" } ?: "—"),
            "Saved twice" to if (dups.isEmpty()) "None" else dups.joinToString("; ") { d -> "lines ${d.joinToString(" and ") { "${it.line}" }}: ${d[0].site}" },
            "Without tags" to "${all.count { it.tags.isEmpty() }}",
        ),
        text = if (shown.isEmpty()) "No link matches." else shown.joinToString("\n") { it.url },
        columns = listOf("Title", "Site", "Tags", "Link"),
        rows = shown.map { listOf(it.title, it.site, it.tags.joinToString(" "), it.url) },
        note = "Links stay on this phone. Long-press a link above to select and copy it. Never save passwords here; use a password manager for those.",
    )
}
