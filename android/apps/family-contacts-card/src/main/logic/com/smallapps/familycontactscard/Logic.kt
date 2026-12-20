package com.smallapps.familycontactscard

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Output
import com.smallapps.common.fail

private val TWO_DIGIT_AREAS = setOf("21", "22", "41", "42", "51", "52", "53", "55", "61", "71", "81", "91")

/** A phone number read and checked: how to dial it inside Pakistan and from abroad. */
data class Phone(val local: String, val international: String, val kind: String)

data class Contact(val name: String, val relation: String, val phone: Phone, val note: String)

/** Pakistan's national helplines, added to the card when asked. */
val HELPLINES = listOf("Rescue" to "1122", "Police" to "15", "Edhi ambulance" to "115", "Fire brigade" to "16")

/**
 * Reads a number written the way people write them in Pakistan: 0300-1234567, +92 300 1234567, 0092..., 021-34567890,
 * short helplines like 1122, or a foreign number starting with + and its country code.
 */
fun readPhone(raw: String, where: String): Phone {
    val t = raw.trim()
    if (t.isEmpty()) fail("$where: the phone number is missing.")
    if (!Regex("""^\+?[\d\s\-().]+$""").matches(t)) fail("$where: \"$t\" is not a phone number. Use digits, like 0300-1234567.")
    val d = t.filter { it.isDigit() }
    val plus = t.startsWith("+")
    // Bring every Pakistani form to the national form 0XXXXXXXXXX.
    val national = when {
        // People often keep the 0 after the country code (+92 0300 ...); drop it.
        plus && d.startsWith("92") -> "0" + d.drop(2).removePrefix("0")
        !plus && d.startsWith("0092") -> "0" + d.drop(4).removePrefix("0")
        !plus && d.startsWith("92") && d.length == 12 -> "0" + d.drop(2)
        plus -> {
            if (d.length !in 8..15) fail("$where: a foreign number has 8 to 15 digits after the +.")
            return Phone("+$d", "+$d", "Foreign")
        }
        else -> d
    }
    return when {
        !national.startsWith("0") && national.length in 2..5 -> Phone(national, "Dial in Pakistan only", "Short code")
        national.startsWith("03") -> {
            if (national.length != 11) fail("$where: a mobile number has 11 digits, like 0300-1234567 (\"$t\" has ${national.length}).")
            Phone("${national.take(4)}-${national.drop(4)}", "+92 ${national.drop(1).take(3)} ${national.drop(4)}", "Mobile")
        }
        national.startsWith("0") && national.length in 10..11 && national[1] != '0' -> {
            // Big cities have 2-digit area codes (021, 042, 051 ...); smaller towns 3-digit ones (0544, 0992 ...).
            val area = if (national.length == 11 || national.substring(1, 3) in TWO_DIGIT_AREAS) 3 else 4
            Phone("${national.take(area)}-${national.drop(area)}", "+92 ${national.drop(1).take(area - 1)} ${national.drop(area)}", "Landline")
        }
        else -> fail("$where: \"$t\" is not a complete number. Mobiles look like 0300-1234567, landlines like 021-34567890.")
    }
}

/** Lines like "Tariq Khan, Father, 0300-1234567, has the car". Order is the order to call in. */
fun parseContacts(text: String?): List<Contact> {
    val lines = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    if (lines.isEmpty()) fail("Add at least one contact, like \"Tariq Khan, Father, 0300-1234567\".")
    if (lines.size > 50) fail("Keep the card to 50 contacts or fewer.")
    return lines.mapIndexed { i, line ->
        val p = line.split(",").map { it.trim() }
        if (p.size < 3 || p[0].isEmpty()) fail("Line ${i + 1}: write name, relation, phone, like \"Tariq Khan, Father, 0300-1234567\".")
        if (p[0].length > 60) fail("Line ${i + 1}: the name is too long.")
        Contact(p[0], p[1].ifEmpty { "Contact" }, readPhone(p[2], "Line ${i + 1}"), p.drop(3).filter { it.isNotEmpty() }.joinToString(", "))
    }
}

val BLOOD = listOf("Not known", "A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-")

fun buildSpec() = AppSpec(
    title = "Family Contacts Card",
    tagline = "Emergency contacts",
    fields = listOf(
        Field("owner", "Card for (name)", FieldType.TEXT, "Ayesha Khan"),
        Field("blood", "Blood group", FieldType.SELECT, "B+", BLOOD),
        Field("medical", "Medical notes (allergies, medicines, conditions)", FieldType.TEXT, "Asthma, allergic to penicillin"),
        Field("address", "Home address", FieldType.TEXT, "House 12, Street 4, G-9/2, Islamabad"),
        Field("list", "Contacts in the order to call: name, relation, phone, note", FieldType.MULTILINE,
            "Tariq Khan, Father, 0300-1234567, has the car\nSamina Tariq, Mother, +92 321 7654321\nDr. Imran Ali, Family doctor, 051-2345678, clinic till 9 pm\n" +
                "Bilal Khan, Brother, 0092 333 5550001\nKhala Rubina, Aunt (Karachi), 021-34567890",
            help = "Phones like 0300-1234567, +92 300 1234567, 021-34567890, or 1122."),
        Field("helplines", "Add Pakistan helplines (Rescue 1122, Police 15, Edhi 115, Fire 16)", FieldType.CHECK, "true"),
    ),
) { v ->
    val list = parseContacts(v["list"])
    val owner = v["owner"].orEmpty().trim().ifEmpty { fail("Write whose card this is.") }
    val blood = v["blood"]?.takeIf { it in BLOOD } ?: "Not known"
    val dupes = list.groupBy { it.phone.local }.filter { it.value.size > 1 }.map { (n, c) -> "$n (${c.joinToString(" and ") { it.name }})" }
    val card = buildString {
        appendLine("IN CASE OF EMERGENCY")
        appendLine("Name: $owner")
        appendLine("Blood group: $blood")
        v["medical"]?.trim()?.takeIf { it.isNotEmpty() }?.let { appendLine("Medical: $it") }
        v["address"]?.trim()?.takeIf { it.isNotEmpty() }?.let { appendLine("Address: $it") }
        appendLine("Call in this order:")
        list.forEachIndexed { i, c -> appendLine("${i + 1}. ${c.name} (${c.relation}): ${c.phone.local}" + if (c.note.isNotEmpty()) " - ${c.note}" else "") }
        if (v["helplines"] == "true") append("Helplines: " + HELPLINES.joinToString(", ") { "${it.first} ${it.second}" })
    }.trim()
    val first = list.first()
    Output(
        items = listOf(
            "Call first" to "${first.name} (${first.relation}), ${first.phone.local}",
            "Contacts on the card" to "${list.size} (${list.count { it.phone.kind == "Mobile" }} mobile, ${list.count { it.phone.kind == "Landline" }} landline" +
                (list.count { it.phone.kind == "Foreign" }.takeIf { it > 0 }?.let { ", $it foreign" } ?: "") + ")",
            "Same number twice" to dupes.joinToString("; ").ifEmpty { "None" },
            "Only one mobile to call?" to if (list.filter { it.phone.kind == "Mobile" }.map { it.phone.local }.distinct().size < 2) "Yes: add a second mobile in case the first is off" else "No, there is a backup",
        ),
        text = card,
        columns = listOf("#", "Name", "Relation", "Dial in Pakistan", "Dial from abroad"),
        rows = list.mapIndexed { i, c -> listOf("${i + 1}", c.name, c.relation, c.phone.local, c.phone.international) },
        note = "Copy the card and keep it in your wallet, on the fridge, or as your phone's lock-screen note. Numbers are checked for length only, not that they are in use.",
    )
}
