package com.smallapps.qrandbarcodescanner

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Output
import com.smallapps.common.Rows
import com.smallapps.common.fail
import java.time.LocalDateTime
import java.util.Locale

/*
 * The form part: check a barcode number by hand (EAN-13, UPC-A, EAN-8, ISBN-10) and keep a searchable
 * history of scans. The camera part (MainActivity) decodes QR codes with QrDetect/QrDecoder and product
 * barcodes with Barcode, all in this folder and tested on the JVM.
 */

/** What a scanned text is, for the label and the warning shown with it. */
fun kindOf(content: String): String {
    val t = content.trim()
    val low = t.lowercase(Locale.US)
    return when {
        low.startsWith("http://") || low.startsWith("https://") || low.startsWith("www.") -> "Link"
        low.startsWith("wifi:") -> "Wi-Fi"
        low.startsWith("tel:") -> "Phone number"
        low.startsWith("mailto:") || low.startsWith("matmsg:") -> "Email"
        low.startsWith("smsto:") || low.startsWith("sms:") -> "SMS"
        low.startsWith("begin:vcard") || low.startsWith("mecard:") -> "Contact"
        low.startsWith("geo:") -> "Map location"
        t.isNotEmpty() && t.all { it.isDigit() } -> "Number"
        else -> "Text"
    }
}

/**
 * Plain warnings about a scanned link; the app never opens it. Every link gets the first warning;
 * the others point out tricks used in fake QR stickers (on parking meters, payment stands and posters).
 */
fun linkWarnings(url: String): List<String> {
    val out = arrayListOf("Shown as text only: check the address before you open it yourself.")
    val low = url.trim().lowercase(Locale.US)
    val rest = low.substringAfter("://", low)
    val authority = rest.substringBefore('/').substringBefore('?').substringBefore('#')
    val host = authority.substringAfterLast('@').substringBefore(':')
    if (low.startsWith("http://")) out += "Not encrypted (http, not https): do not type passwords or card numbers there."
    if ('@' in authority) out += "The part before @ is not the website. The real site is $host."
    if (host.split('.').any { it.startsWith("xn--") }) out += "The address uses look-alike letters (xn--): it may imitate a known site."
    if (host.matches(Regex("""\d{1,3}(\.\d{1,3}){3}"""))) out += "The address is a bare number (IP address), not a named website."
    if (listOf("bit.ly", "tinyurl.com", "t.co", "goo.gl", "is.gd", "cutt.ly", "rb.gy").any { host == it || host.endsWith(".$it") })
        out += "A short link hides where it really goes."
    return out
}

/** Wi-Fi QR text (WIFI:T:WPA;S:name;P:password;;) as network name, security and password; null if not that format. */
fun wifiInfo(content: String): Triple<String, String, String>? {
    if (!content.trim().lowercase(Locale.US).startsWith("wifi:")) return null
    val fields = HashMap<String, String>()
    val body = content.trim().substring(5)
    var key = StringBuilder(); var value = StringBuilder(); var inValue = false
    var i = 0
    while (i < body.length) {
        val c = body[i]
        when {
            c == '\\' && i + 1 < body.length -> { (if (inValue) value else key).append(body[i + 1]); i++ }
            c == ':' && !inValue -> inValue = true
            c == ';' -> { if (key.isNotEmpty()) fields[key.toString().uppercase(Locale.US)] = value.toString(); key = StringBuilder(); value = StringBuilder(); inValue = false }
            else -> (if (inValue) value else key).append(c)
        }
        i++
    }
    if (key.isNotEmpty()) fields[key.toString().uppercase(Locale.US)] = value.toString()
    val ssid = fields["S"] ?: return null
    val sec = fields["T"]?.takeIf { it.isNotBlank() && !it.equals("nopass", true) } ?: "open, no password"
    return Triple(ssid, sec, fields["P"] ?: "")
}

/** One line of the scan history: "2026-12-17 10:05, QR, content" (line breaks in the content become " / "). */
fun historyLine(at: LocalDateTime, type: String, content: String): String =
    String.format(Locale.US, "%04d-%02d-%02d %02d:%02d, %s, %s", at.year, at.monthValue, at.dayOfMonth, at.hour, at.minute, type,
        content.trim().replace(Regex("""\s*[\r\n]+\s*"""), " / "))

val CODE_TYPES = listOf("QR", "EAN-13", "UPC-A", "EAN-8")

data class Scan(val at: String, val type: String, val content: String, val kind: String)

fun parseHistory(text: String?): List<Scan> =
    text.orEmpty().lines().withIndex().filter { it.value.isNotBlank() }.map { (i, raw) ->
        val p = Rows.fields(raw.trim(), limit = 3)
        if (p.size < 3 || p[2].isEmpty()) fail("History line ${i + 1}: write date time, type, content, like \"2026-12-17 10:05, QR, hello\".")
        val m = Regex("""^(\d{4}-\d{2}-\d{2}) (\d{2}):(\d{2})$""").matchEntire(p[0])
            ?: fail("History line ${i + 1}: write the date and time as YYYY-MM-DD HH:MM.")
        Dates.parse(m.groupValues[1], "the date on history line ${i + 1}")
        if (m.groupValues[2].toInt() > 23 || m.groupValues[3].toInt() > 59) fail("History line ${i + 1}: the time ${m.groupValues[2]}:${m.groupValues[3]} is not a real time.")
        val type = CODE_TYPES.firstOrNull { it.equals(p[1], true) } ?: fail("History line ${i + 1}: the type must be QR, EAN-13, UPC-A or EAN-8.")
        Scan(p[0], type, p[2], if (type == "QR") kindOf(p[2]) else "Product barcode")
    }

// GS1 prefixes (first three digits of an EAN-13; a UPC-A counts as 0 + its digits), from the GS1 list of
// member organisations. A prefix says which GS1 office issued the number, not where the product was made.
private val PREFIXES: List<Triple<Int, Int, String>> = listOf(
    Triple(0, 19, "GS1 US (USA & Canada)"), Triple(20, 29, "Store's own code (restricted use)"), Triple(30, 39, "GS1 US (medicines)"),
    Triple(40, 49, "Store's own code (restricted use)"), Triple(50, 59, "Coupon (GS1 US)"), Triple(60, 139, "GS1 US (USA & Canada)"),
    Triple(200, 299, "Store's own code, such as weighed items"), Triple(300, 379, "GS1 France"), Triple(400, 440, "GS1 Germany"),
    Triple(450, 459, "GS1 Japan"), Triple(460, 469, "GS1 Russia"), Triple(471, 471, "GS1 Taiwan"), Triple(479, 479, "GS1 Sri Lanka"),
    Triple(480, 480, "GS1 Philippines"), Triple(489, 489, "GS1 Hong Kong"), Triple(490, 499, "GS1 Japan"), Triple(500, 509, "GS1 UK"),
    Triple(520, 521, "GS1 Greece"), Triple(540, 549, "GS1 Belgium & Luxembourg"), Triple(560, 560, "GS1 Portugal"),
    Triple(570, 579, "GS1 Denmark"), Triple(590, 590, "GS1 Poland"), Triple(600, 601, "GS1 South Africa"), Triple(616, 616, "GS1 Kenya"),
    Triple(622, 622, "GS1 Egypt"), Triple(625, 625, "GS1 Jordan"), Triple(626, 626, "GS1 Iran"), Triple(627, 627, "GS1 Kuwait"),
    Triple(628, 628, "GS1 Saudi Arabia"), Triple(629, 629, "GS1 UAE"), Triple(640, 649, "GS1 Finland"), Triple(690, 699, "GS1 China"),
    Triple(700, 709, "GS1 Norway"), Triple(729, 729, "GS1 Israel"), Triple(730, 739, "GS1 Sweden"), Triple(750, 750, "GS1 Mexico"),
    Triple(754, 755, "GS1 Canada"), Triple(760, 769, "GS1 Switzerland"), Triple(789, 790, "GS1 Brazil"), Triple(800, 839, "GS1 Italy"),
    Triple(840, 849, "GS1 Spain"), Triple(868, 869, "GS1 Türkiye"), Triple(870, 879, "GS1 Netherlands"), Triple(880, 880, "GS1 South Korea"),
    Triple(885, 885, "GS1 Thailand"), Triple(888, 888, "GS1 Singapore"), Triple(890, 890, "GS1 India"), Triple(893, 893, "GS1 Vietnam"),
    Triple(896, 896, "GS1 Pakistan"), Triple(899, 899, "GS1 Indonesia"), Triple(900, 919, "GS1 Austria"), Triple(930, 939, "GS1 Australia"),
    Triple(940, 949, "GS1 New Zealand"), Triple(955, 955, "GS1 Malaysia"), Triple(977, 977, "Magazine or journal (ISSN)"),
    Triple(978, 979, "Book (ISBN)"), Triple(981, 984, "Coupon"), Triple(990, 999, "Coupon"),
)

fun gs1Prefix(ean13: String): String {
    val p = ean13.take(3).toInt()
    return PREFIXES.firstOrNull { p in it.first..it.second }?.third ?: "Not in this app's list of common prefixes"
}

fun isbn10Valid(isbn: String): Boolean {
    if (!isbn.matches(Regex("""\d{9}[\dX]"""))) return false
    var sum = 0
    for (i in 0 until 10) sum += (10 - i) * (if (isbn[i] == 'X') 10 else isbn[i] - '0')
    return sum % 11 == 0
}

/** A typed barcode number checked: result lines (label to value). Spaces and dashes are ignored. */
fun checkCode(raw: String): List<Pair<String, String>> {
    val code = raw.replace(Regex("""[\s-]"""), "").uppercase(Locale.US)
    if (code.isEmpty()) return emptyList()
    if (code.length == 10 && code.matches(Regex("""\d{9}[\dX]"""))) {
        val ok = isbn10Valid(code)
        val body = "978" + code.take(9)
        return listOf(
            "Barcode check" to (if (ok) "Valid ISBN-10" else "Wrong check digit for an ISBN-10"),
            "Check digit" to (if (ok) "${code.last()} is right" else "The last character ${code.last()} does not fit the other nine"),
            "Same book as ISBN-13" to (if (ok) body + Barcode.checkDigit(body) else "Fix the ISBN-10 first"),
        )
    }
    if (!code.all { it.isDigit() }) fail("Use only digits in the barcode number (and X only at the end of an ISBN-10).")
    fun verify(type: String, full: String, prefix: String?): List<Pair<String, String>> {
        val want = Barcode.checkDigit(full.dropLast(1))
        val got = full.last() - '0'
        return listOfNotNull(
            "Barcode check" to (if (want == got) "Valid $type" else "Wrong check digit: not a valid $type"),
            "Check digit" to (if (want == got) "$got is right" else "Should be $want, not $got (or another digit was misread)"),
            prefix?.let { "Number issued by" to gs1Prefix(it) },
        )
    }
    fun added(type: String, body: String, prefix: String?): List<Pair<String, String>> = listOfNotNull(
        "Barcode check" to "Check digit added: full $type is ${body + Barcode.checkDigit(body)}",
        "Check digit" to "${Barcode.checkDigit(body)}",
        prefix?.let { "Number issued by" to gs1Prefix(it) },
    )
    return when (code.length) {
        7 -> added("EAN-8", code, null)
        8 -> verify("EAN-8", code, null)
        11 -> added("UPC-A", code, "0$code")
        12 -> {
            val r = verify("UPC-A", code, "0$code")
            if (r[0].second.startsWith("Valid")) r
            else r + ("If it is an EAN-13 missing its last digit" to "the full code would be ${code + Barcode.checkDigit(code)}")
        }
        13 -> verify(if (code.startsWith("978") || code.startsWith("979")) "EAN-13 (ISBN-13)" else "EAN-13", code, code)
        else -> fail("A barcode number has 8, 12 or 13 digits, or 7, 11 or 12 without its check digit (an ISBN-10 has 10). This one has ${code.length}.")
    }
}

val SHOW = listOf("All scans", "QR codes", "Product barcodes", "Links only")

fun buildSpec() = AppSpec(
    title = "QR & Barcode Scanner",
    tagline = "Scan codes with the camera",
    fields = listOf(
        Field("code", "Barcode number to check", FieldType.TEXT, "4006381333931",
            help = "EAN-13, UPC-A, EAN-8 or ISBN-10, as printed under the bars. Leave off the last digit to work it out."),
        Field("history", "Scan history: date time, type, content", FieldType.MULTILINE, "",
            help = "\"Save to history\" above adds a line. You can edit or delete lines here."),
        Field("search", "Search the history", FieldType.TEXT, ""),
        Field("show", "Show", FieldType.SELECT, SHOW[0], SHOW),
    ),
) { v ->
    val check = checkCode(v["code"].orEmpty())
    val all = parseHistory(v["history"])
    if (check.isEmpty() && all.isEmpty()) fail("Type a barcode number to check, or scan a code and save it to the history.")
    val q = v["search"].orEmpty().trim().lowercase(Locale.US)
    if (q.length > 100) fail("Keep the search under 100 characters.")
    val show = v["show"] ?: SHOW[0]
    if (show !in SHOW) fail("Choose what to show.")
    val shown = all.filter { s ->
        (q.isEmpty() || s.content.lowercase(Locale.US).contains(q) || s.type.lowercase(Locale.US).contains(q) || s.at.contains(q)) &&
            when (show) { SHOW[1] -> s.type == "QR"; SHOW[2] -> s.type != "QR"; SHOW[3] -> s.kind == "Link"; else -> true }
    }.sortedByDescending { it.at }
    val items = check + listOf(
        "Scans in history" to "${all.size}",
        "Shown below" to "${shown.size}",
        "Links among them (not opened)" to "${shown.count { it.kind == "Link" }}",
    )
    Output(
        items = items,
        columns = if (shown.isEmpty()) emptyList() else listOf("When", "Type", "What", "Content"),
        rows = shown.map { listOf(it.at, it.type, it.kind, if (it.content.length > 60) it.content.take(57) + "…" else it.content) },
        note = if (all.isNotEmpty() && shown.isEmpty()) "No scan matches the search." else
            "A prefix shows which GS1 office issued a barcode number, not the country where the product was made.",
    )
}
