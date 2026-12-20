package com.smallapps.emergencysos

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.Rows
import com.smallapps.common.fail
import java.util.Locale

/*
 * The form keeps the contacts and the message; the big SOS button (MainActivity) gets one location fix and
 * opens the phone's own SMS or share screen with the message filled in. The user presses Send themselves:
 * the app never sends a message or places a call by itself.
 */

data class Contact(val name: String, val number: String, val note: String)

/** Digits of a phone number with an optional leading +; spaces, dashes, dots and brackets are dropped. */
fun cleanNumber(raw: String, where: String): String {
    val s = raw.trim().replace(Regex("""[\s\-.()]"""), "")
    if (!s.matches(Regex("""\+?\d+"""))) fail("$where: a phone number may have only digits, spaces, dashes and a + at the start.")
    val digits = s.count { it.isDigit() }
    if (digits < 7 || digits > 15) fail("$where: a phone number has 7 to 15 digits; this one has $digits.")
    return s
}

/** What kind of number it is, for Pakistan: mobiles can receive SMS, landlines usually cannot. */
fun numberNote(n: String): String {
    val d = when {
        n.startsWith("+92") -> "0" + n.drop(3)
        n.startsWith("0092") -> "0" + n.drop(4)
        n.startsWith("92") && n.length == 12 -> "0" + n.drop(2)
        n.startsWith("+") || n.startsWith("00") -> return "International"
        else -> n
    }
    return when {
        d.matches(Regex("""03\d{9}""")) -> "Pakistani mobile"
        d.startsWith("03") -> "Check: a Pakistani mobile has 11 digits (03xx xxxxxxx)"
        d.startsWith("0") -> "Landline? SMS may not arrive"
        else -> "Check the number (no 0 or + at the start)"
    }
}

/** Lines "Name, phone". Blank lines are skipped; the same number twice is refused. */
fun parseContacts(text: String?): List<Contact> {
    val out = ArrayList<Contact>()
    text.orEmpty().lines().withIndex().filter { it.value.isNotBlank() }.forEach { (i, line) ->
        val p = Rows.fields(line.trim(), 2, limit = 2)
        if (p.size != 2 || p[0].isEmpty() || p[1].isEmpty()) fail("Contact line ${i + 1}: write a name, a comma and the number, like \"Ammi, 0300 1234567\".")
        if (p[0].length > 40) fail("Contact line ${i + 1}: keep the name under 40 characters.")
        val n = cleanNumber(p[1], "Contact line ${i + 1}")
        if (out.any { it.number == n }) fail("Contact line ${i + 1}: ${p[1]} is already in the list.")
        out += Contact(p[0], n, numberNote(n))
    }
    if (out.size > 10) fail("Keep the list to 10 contacts: the SMS screen gets slow and messages may be held as spam.")
    return out
}

/** A link that opens the point in Google Maps (and in most map apps and browsers), to 5 decimals (about 1 m). */
fun mapsLink(lat: Double, lon: Double): String {
    if (lat !in -90.0..90.0 || lon !in -180.0..180.0) fail("The location must be latitude -90 to 90 and longitude -180 to 180.")
    return String.format(Locale.US, "https://maps.google.com/?q=%.5f,%.5f", lat, lon)
}

/** A location fix: where, how accurate (metres; NaN when the phone does not say), when (HH:MM) and whether it is an older remembered one. */
data class Fix(val lat: Double, val lon: Double, val accuracyM: Double, val time: String, val old: Boolean = false)

private val PLACEHOLDER = Regex("""\{([^{}]*)\}""")
val PLACEHOLDERS = listOf("link", "accuracy", "time", "lat", "lon")

/** Checks the message: it needs {link}, only known placeholders, and at most 600 characters. */
fun checkTemplate(t: String?) : String {
    val s = t.orEmpty().trim()
    if (s.isEmpty()) fail("Write the message to send.")
    if (s.length > 600) fail("Keep the message under 600 characters (it is ${s.length}).")
    PLACEHOLDER.findAll(s).map { it.groupValues[1] }.firstOrNull { it.lowercase(Locale.US) !in PLACEHOLDERS }?.let {
        fail("Unknown placeholder {$it}. Use {link}, {accuracy} or {time} (and {lat}, {lon}).")
    }
    if (!s.contains("{link}", ignoreCase = true)) fail("Put {link} in the message, so your contacts get your location.")
    return s
}

/** The message with the placeholders filled from [fix]; without a fix, the link says the location was not found. */
fun fillTemplate(template: String, fix: Fix?): String = PLACEHOLDER.replace(checkTemplate(template)) { m ->
    when (m.groupValues[1].lowercase(Locale.US)) {
        "link" -> fix?.let { mapsLink(it.lat, it.lon) } ?: "(my phone could not find my location)"
        "accuracy" -> fix?.takeIf { !it.accuracyM.isNaN() }?.let { Num.fmt(it.accuracyM, 0) } ?: "?"
        "time" -> fix?.let { it.time + if (it.old) " (older remembered location)" else "" } ?: "?"
        "lat" -> fix?.let { String.format(Locale.US, "%.5f", it.lat) } ?: "?"
        else -> fix?.let { String.format(Locale.US, "%.5f", it.lon) } ?: "?"
    }
}

// The GSM 03.38 default alphabet (one 7-bit unit each) and its extension table (two units each: escape + character).
private const val GSM = "@£\$¥èéùìòÇ\nØø\rÅåΔ_ΦΓΛΩΠΨΣΘΞÆæßÉ !\"#¤%&'()*+,-./0123456789:;<=>?¡ABCDEFGHIJKLMNOPQRSTUVWXYZÄÖÑÜ§¿abcdefghijklmnopqrstuvwxyzäöñüà"
private const val GSM_EXT = "^{}\\[~]|€\u000C"

/**
 * How the phone sends [text] as SMS: (units, parts, encoding). Plain-alphabet text goes as GSM 7-bit,
 * 160 per single message or 153 per part when split; anything else (Urdu, emoji) goes as UCS-2,
 * 70 per single message or 67 per part (an emoji counts as 2).
 */
fun smsParts(text: String): Triple<Int, Int, String> {
    if (text.all { it in GSM || it in GSM_EXT }) {
        val units = text.length + text.count { it in GSM_EXT }
        return Triple(units, if (units <= 160) 1 else (units + 152) / 153, "GSM 7-bit")
    }
    val units = text.length
    return Triple(units, if (units <= 70) 1 else (units + 66) / 67, "Unicode (UCS-2)")
}

/** Recipients for an smsto: address: the numbers separated by semicolons. */
fun smsRecipients(contacts: List<Contact>): String = contacts.joinToString(";") { it.number }

/** HH:MM from a clock time in milliseconds and the phone's time zone offset in minutes. */
fun clock(epochMs: Long, offsetMinutes: Int): String {
    val minutes = Math.floorMod(epochMs / 60_000 + offsetMinutes, 24L * 60)
    return String.format(Locale.US, "%02d:%02d", minutes / 60, minutes % 60)
}

const val DEFAULT_MESSAGE = "EMERGENCY: I need help. My location: {link} (accurate to about {accuracy} m, at {time}). Please call me or come."

fun buildSpec() = AppSpec(
    title = "Emergency SOS",
    tagline = "Send location to contacts",
    fields = listOf(
        Field("contacts", "Your emergency contacts: name, phone", FieldType.MULTILINE, "",
            help = "One per line, like \"Ammi, 0300 1234567\". Up to 10. Mobiles can receive SMS; landlines usually cannot."),
        Field("message", "Message", FieldType.MULTILINE, DEFAULT_MESSAGE,
            help = "{link} becomes a map link to where you are; {accuracy} metres and {time} of the fix are filled in too."),
        Field("lat", "Preview latitude", default = "31.52037", help = "Only for the preview below. The SOS button uses your live location."),
        Field("lon", "Preview longitude", default = "74.35875"),
        Field("accuracy", "Preview accuracy (m)", default = "12"),
    ),
) { v ->
    val contacts = parseContacts(v["contacts"])
    val lat = Num.parse(v["lat"], "the preview latitude", -90.0, 90.0)
    val lon = Num.parse(v["lon"], "the preview longitude", -180.0, 180.0)
    val acc = Num.parse(v["accuracy"], "the preview accuracy", 0.0, 100_000.0)
    val msg = fillTemplate(v["message"] ?: "", Fix(lat, lon, acc, "10:30"))
    val (units, parts, enc) = smsParts(msg)
    val mobiles = contacts.count { it.note == "Pakistani mobile" || it.note == "International" }
    Output(
        items = listOf(
            "Contacts" to if (contacts.isEmpty()) "None yet: add them above" else "${contacts.size} ($mobiles mobile)",
            "SMS size" to "$parts ${if (parts == 1) "part" else "parts"} per contact ($units ${if (enc == "GSM 7-bit") "characters" else "Unicode units"}, $enc)",
            "Messages the phone will send" to "${parts * contacts.size} (your normal SMS rates apply)",
            "Map link" to mapsLink(lat, lon),
        ),
        text = msg,
        columns = if (contacts.isEmpty()) emptyList() else listOf("Name", "Number", "Note"),
        rows = contacts.map { listOf(it.name, it.number, it.note) },
        note = "The SOS button opens your SMS app with this message filled in; you press Send. " +
            "It never sends or calls by itself. In Pakistan: Police 15, Rescue 1122.",
    )
}
