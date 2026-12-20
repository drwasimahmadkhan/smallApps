package com.smallapps.qrcodemaker

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import java.net.URLEncoder

val KINDS = listOf("Text or link", "Phone number", "SMS message", "Email", "Contact card")
val LEVELS = listOf("Low (survives about 7% damage)", "Medium (about 15%)", "Quartile (about 25%)", "High (about 30%)")
private val ECCS = listOf(Ecc.L, Ecc.M, Ecc.Q, Ecc.H)

private val emailRe = Regex("""^[^\s@]+@[^\s@]+\.[^\s@]+$""")

/** A phone number with spaces, dashes, dots and brackets removed; 7 to 15 digits, optional leading +. */
fun cleanPhone(s: String): String {
    val t = s.trim().replace(Regex("""[\s\-.()]"""), "")
    if (t.isEmpty()) fail("Type the phone number, like 0300 1234567 or +92 300 1234567.")
    if (!Regex("""^\+?\d+$""").matches(t)) fail("A phone number may only have digits, spaces, dashes and a leading +.")
    val digits = t.count { it.isDigit() }
    if (digits !in 7..15) fail("A phone number has 7 to 15 digits; this one has $digits.")
    return t
}

/** vCard 3.0 text escaping (RFC 2426): backslash, comma, semicolon and line breaks. */
fun vcardEscape(s: String) = s.replace("\\", "\\\\").replace(",", "\\,").replace(";", "\\;").replace("\r\n", "\\n").replace("\n", "\\n")

private fun urlPart(s: String) = URLEncoder.encode(s, "UTF-8").replace("+", "%20")

/** The exact text stored in the code for what the user typed. */
fun payload(kind: String, main: String?, extra: String?): String {
    val m = main.orEmpty().trim()
    val x = extra.orEmpty().trim()
    return when (kind) {
        "Phone number" -> "tel:" + cleanPhone(m)
        "SMS message" -> "SMSTO:" + cleanPhone(m) + ":" + x
        "Email" -> {
            if (!emailRe.matches(m)) fail("Type an email address like name@example.com.")
            "mailto:$m" + if (x.isNotEmpty()) "?subject=" + urlPart(x) else ""
        }
        "Contact card" -> {
            if (x.isEmpty()) fail("Type the name for the contact card in the second box.")
            val tel = cleanPhone(m)
            "BEGIN:VCARD\nVERSION:3.0\nN:${vcardEscape(x)};;;;\nFN:${vcardEscape(x)}\nTEL:$tel\nEND:VCARD"
        }
        "Text or link" -> {
            if (main.isNullOrBlank()) fail("Type the text or link to put in the QR code.")
            main.trimEnd()
        }
        else -> fail("Choose what to share.")
    }
}

fun levelOf(label: String?): Ecc = ECCS.getOrNull(LEVELS.indexOf(label)) ?: fail("Choose an error correction level.")

/** The code for these form values (used by the screen too, so what is drawn is what is described). */
fun makeCode(v: Map<String, String>): Pair<String, QrCode> {
    val text = payload(v["kind"] ?: "", v["main"], v["extra"])
    val e = levelOf(v["level"])
    val bytes = text.toByteArray(Charsets.UTF_8)
    if (Qr.versionFor(bytes.size, e) == null) {
        fail("Too long for one QR code: ${bytes.size} bytes, and the most at this level is ${Qr.maxBytes(40, e)}. Shorten it or pick a lower error correction level.")
    }
    return text to Qr.encode(bytes, e)
}

fun buildSpec() = AppSpec(
    title = "QR Code Maker",
    tagline = "Create QR codes to share",
    fields = listOf(
        Field("kind", "What to share", FieldType.SELECT, KINDS[0], options = KINDS),
        Field("main", "Text, link, phone number or email", FieldType.MULTILINE, "https://www.pbs.gov.pk",
            help = "For a phone number, SMS or contact card, type the number here, like 0300 1234567."),
        Field("extra", "SMS text, email subject or contact name", FieldType.TEXT, "",
            help = "Only used for SMS, email and contact card."),
        Field("level", "Error correction", FieldType.SELECT, LEVELS[1], options = LEVELS,
            help = "Higher levels still scan when part of the code is dirty or covered, but make a bigger code."),
    ),
) { v -> makeCode(v).let { (text, code) -> describe(text, code, v["kind"]) } }

/** The result card for a made code. */
fun describe(text: String, code: QrCode, kind: String?): Output {
    val e = code.ecc
    val bytes = text.toByteArray(Charsets.UTF_8).size
    val cap = Qr.maxBytes(code.version, e)
    val notes = ArrayList<String>()
    if (kind == "Text or link" && Regex("""^www\.""", RegexOption.IGNORE_CASE).containsMatchIn(text)) {
        notes += "Start a link with https:// so phone cameras open it as a link."
    }
    if (code.version > 15) notes += "This is a large code; print it or show it full screen so a camera can read the small squares."
    notes += "Point another phone's camera at the code above to scan it. To send it, take a screenshot; " +
        "this app shares the text, not the picture."
    return Output(
        items = listOf(
            "QR code" to "Version ${code.version}, ${code.size} × ${code.size} squares",
            "Space used" to "$bytes of $cap bytes (${Num.pct(bytes * 100.0 / cap, 0)})",
            "Still scans with damage up to" to e.recovers,
            "Mask pattern" to "${code.mask}",
        ),
        text = text,
        note = notes.joinToString(" "),
    )
}
