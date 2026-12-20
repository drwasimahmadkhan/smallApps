package com.smallapps.quickcontactsdial

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

/** dial: what to type on a Pakistani phone; intl: the same number from abroad; wa: digits for a wa.me link (null if none). */
data class Phone(val kind: String, val dial: String, val intl: String, val wa: String?, val key: String)
data class Contact(val number: Int, val name: String, val phone: Phone, val group: String)

/** Pakistan's national emergency and help numbers (PTA / provincial services). */
val EMERGENCY = listOf("Police" to "15", "Rescue 1122 (ambulance, fire, rescue)" to "1122", "Edhi ambulance" to "115", "Fire brigade" to "16", "Motorway police" to "130")

fun normalize(raw: String, label: String): Phone {
    val s = raw.trim()
    if (s.isEmpty()) fail("$label: write a phone number.")
    if (!Regex("""^\+?[\d\s\-().]+$""").matches(s)) fail("$label: \"$s\" has letters or symbols. Use digits, spaces, dashes and an optional + only.")
    val d = s.replace(Regex("""[\s\-().]"""), "")
    val digits = d.removePrefix("+")
    // Pakistan numbers in any common form: 0300..., +92 300..., 0092 300..., 92300...
    val national = when {
        d.startsWith("+92") -> d.drop(3)
        d.startsWith("0092") -> d.drop(4)
        d.startsWith("92") && d.length == 12 && d[2] == '3' -> d.drop(2)
        d.startsWith("0") && !d.startsWith("00") -> d.drop(1)
        else -> null
    }
    if (national != null) {
        if (Regex("^3\\d{9}$").matches(national)) return Phone("Mobile", "0${national.take(3)} ${national.drop(3)}", "+92 ${national.take(3)} ${national.drop(3)}", "92$national", "92$national")
        if (Regex("^[24-9]\\d{8,9}$").matches(national)) return Phone("Landline", "0$national", "+92 $national", "92$national", "92$national")
        fail("$label: $s is not a complete Pakistani number. Mobiles are 11 digits like 0300 1234567; landlines start with the city code like 042 35761234.")
    }
    if (d.startsWith("+") || d.startsWith("00")) {
        val intl = if (d.startsWith("00")) d.drop(2) else digits
        if (!Regex("^[1-9]\\d{7,14}$").matches(intl)) fail("$label: an international number has 8 to 15 digits after the + (country code first).")
        return Phone("International", "+$intl", "+$intl", intl, intl)
    }
    if (Regex("^\\d{2,5}$").matches(d)) return Phone("Short code", d, "— (dial in Pakistan)", null, d)
    if (Regex("^111\\d{6}$").matches(d)) return Phone("UAN", "${d.take(3)} ${d.substring(3, 6)} ${d.drop(6)}", "— (add the city code)", null, d)
    fail("$label: \"$s\" is not a phone number I can read. Start Pakistani numbers with 0 or +92, and foreign ones with + and the country code.")
}

fun parseContacts(text: String?): List<Contact> {
    val lines = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    if (lines.size > 200) fail("Keep 200 favourites or fewer.")
    return lines.mapIndexed { i, line ->
        val p = line.split(",").map { it.trim() }
        if (p.size !in 2..3 || p[0].isEmpty()) fail("Line ${i + 1}: write name, number, group, like \"Ammi, 0300 1234567, Family\".")
        Contact(i + 1, p[0], normalize(p[1], "Line ${i + 1} (${p[0]})"), p.getOrElse(2) { "" }.ifEmpty { "Other" })
    }
}

fun buildSpec() = AppSpec(
    title = "Quick Contacts Dial",
    tagline = "One-tap favourite contacts",
    fields = listOf(
        Field("contacts", "Favourites: name, number, group", FieldType.MULTILINE,
            "Ammi, 0300-1234567, Family\nAbbu, +92 321 7654321, Family\nDr. Imran clinic, 042-35761234, Health\nPlumber Rafiq, 0333 5556677, Home\nAli bhai (Dubai), +971 50 123 4567, Family",
            help = "Put the people you call most at the top. Any common form works: 0300 1234567, +92 300 1234567, 0092..., or +971... for abroad."),
        Field("emergency", "Add Pakistan emergency numbers", FieldType.CHECK, "true"),
        Field("group", "Show only group", FieldType.TEXT, "", help = "For example Family. Leave empty to see everyone."),
        Field("pick", "Open favourite number", default = "1"),
    ),
) { v ->
    val mine = parseContacts(v["contacts"])
    val sos = if (v["emergency"] == "true") EMERGENCY.mapIndexed { i, (n, num) -> Contact(mine.size + i + 1, n, normalize(num, n), "Emergency") } else emptyList()
    val all = mine + sos
    if (all.isEmpty()) fail("Add a favourite, like \"Ammi, 0300 1234567, Family\", or tick the emergency numbers.")
    val pick = Num.parseInt(v["pick"], "Favourite number", min = 1, max = all.size)
    val g = v["group"].orEmpty().trim()
    val shown = if (g.isEmpty()) all else all.filter { it.group.equals(g, ignoreCase = true) }
    if (shown.isEmpty()) fail("No favourite is in the group \"$g\". Groups you have: ${all.map { it.group }.distinct().joinToString(", ")}.")
    val firstWith = HashMap<String, Int>()
    all.forEach { firstWith.putIfAbsent(it.phone.key, it.number) }
    fun note(c: Contact) = firstWith.getValue(c.phone.key).let { if (it != c.number) "Same number as #$it" else c.phone.kind }
    val c = all[pick - 1]
    Output(
        items = listOf(
            c.name to c.phone.dial,
            "From abroad" to c.phone.intl,
            "WhatsApp link" to (c.phone.wa?.let { "https://wa.me/$it" } ?: "— (not a WhatsApp number)"),
            "Favourites" to "${mine.size} saved" + (if (sos.isNotEmpty()) " + ${sos.size} emergency" else "") + ", groups: " + all.map { it.group }.distinct().joinToString(", "),
            "Duplicates" to all.filter { firstWith.getValue(it.phone.key) != it.number }.joinToString(", ") { "#${it.number} ${it.name} = #${firstWith.getValue(it.phone.key)}" }.ifEmpty { "None" },
        ),
        text = c.phone.dial.replace(" ", ""),
        columns = listOf("#", "Name", "Group", "Dial", "Type / note"),
        rows = shown.map { listOf("${it.number}", it.name, it.group, it.phone.dial, note(it)) },
        note = "This app cannot place calls itself. To call, long-press the number in the grey box: many phones then offer Call, or choose Copy and paste it in your dialer. Emergency numbers: 15 police, 1122 rescue (where the service runs), 115 Edhi, 16 fire, 130 motorway police.",
    )
}
