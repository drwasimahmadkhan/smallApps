package com.smallapps.allergycard

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Output
import com.smallapps.common.Rows
import com.smallapps.common.fail

val LEVELS = listOf("mild", "moderate", "severe", "anaphylaxis")

data class Allergy(val what: String, val level: Int, val reaction: String)

/** Lines like "Penicillin, severe, swelling and rash": allergen, mild/moderate/severe/anaphylaxis, reaction. */
fun parseAllergies(text: String?): List<Allergy> =
    text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val p = Rows.fields(line, limit = 3)
        if (p.size < 2 || p[0].isEmpty()) fail("Allergy line ${i + 1}: write allergen, severity, reaction, like \"Penicillin, severe, rash\".")
        val lv = LEVELS.indexOf(p[1].lowercase().let { if (it == "anaphylactic" || it == "life-threatening") "anaphylaxis" else it })
        if (lv < 0) fail("Allergy line ${i + 1}: severity must be mild, moderate, severe or anaphylaxis.")
        if (p[0].length > 60) fail("Allergy line ${i + 1}: keep the allergen under 60 characters.")
        Allergy(p[0], lv, p.getOrElse(2) { "" })
    }.sortedByDescending { it.level }

/** Pakistani numbers: mobiles 03XX-XXXXXXX, landlines with area code, or +country code. Returns a tidy form. */
fun parsePhone(s: String, label: String): String {
    val raw = s.trim()
    val d = raw.replace(Regex("""[\s\-()]"""), "")
    if (!Regex("""^\+?\d+$""").matches(d)) fail("$label: write the phone number with digits only, like 0300-1234567.")
    return when {
        d.startsWith("+92") || d.startsWith("0092") -> {
            val rest = d.removePrefix("+92").removePrefix("0092")
            if (rest.length !in 9..10 || rest.startsWith("0")) fail("$label: a +92 number has 9 or 10 digits after +92, without the first 0, like +92 300 1234567.")
            if (rest.startsWith("3") && rest.length != 10) fail("$label: a mobile number has 10 digits after +92, like +92 300 1234567.")
            if (rest.startsWith("3") && rest.length == 10) "+92 ${rest.substring(0, 3)} ${rest.substring(3)}" else "+92 $rest"
        }
        d.startsWith("+") -> if (d.length in 9..16) d else fail("$label: that international number looks too short or too long.")
        d.startsWith("03") -> if (d.length == 11) "${d.substring(0, 4)}-${d.substring(4)}" else fail("$label: a mobile number has 11 digits, like 0300-1234567.")
        d.startsWith("0") && d.length in 10..11 -> d
        d.length in 3..4 -> d // short codes such as 1122 or 115
        else -> fail("$label: write a Pakistani number starting with 0 (like 0300-1234567 or 042-35761234), or +country code.")
    }
}

/** Plain facts about drug families, so the person asks before taking a related medicine. */
fun warnings(list: List<Allergy>): List<String> = list.mapNotNull { a ->
    val w = a.what.lowercase()
    when {
        "penicillin" in w || "amoxicillin" in w -> "${a.what}: also avoid other penicillins such as amoxicillin, ampicillin and co-amoxiclav (Augmentin)"
        listOf("aspirin", "ibuprofen", "nsaid", "brufen", "diclofenac", "disprin").any { it in w } -> "${a.what}: ask before other anti-inflammatory painkillers such as ibuprofen (Brufen), diclofenac and mefenamic acid (Ponstan)"
        "sulfa" in w || "sulpha" in w || "sulfonamide" in w || "septran" in w -> "${a.what}: includes co-trimoxazole (Septran)"
        "latex" in w -> "${a.what}: tell staff before injections, operations or dental work"
        else -> null
    }
}

fun buildSpec() = AppSpec(
    title = "Allergy Card",
    tagline = "Allergies and emergency info card",
    fields = listOf(
        Field("name", "Name on the card", FieldType.TEXT, "Ayesha Khan"),
        Field("blood", "Blood group", FieldType.SELECT, "B+", listOf("Not known", "A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-")),
        Field("allergies", "Allergies: allergen, severity, reaction", FieldType.MULTILINE,
            "Penicillin, severe, swelling and rash\nPeanuts, anaphylaxis, throat swelling\nDust, mild, sneezing",
            help = "Severity: mild, moderate, severe or anaphylaxis."),
        Field("medical", "Conditions and regular medicines", FieldType.TEXT, "Asthma (salbutamol inhaler)"),
        Field("contacts", "Emergency contacts: name, phone", FieldType.MULTILINE, "Ammi, 0300 1234567\nBilal (husband), +92 321 7654321"),
        Field("pen", "Carries an adrenaline (epinephrine) pen", FieldType.CHECK, "true"),
    ),
) { v ->
    val name = v["name"].orEmpty().trim().ifEmpty { fail("Enter the name for the card.") }
    if (name.length > 60) fail("Keep the name under 60 characters.")
    val list = parseAllergies(v["allergies"])
    val contacts = v["contacts"].orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val k = line.lastIndexOf(',')
        if (k <= 0) fail("Contact line ${i + 1}: write name, phone, like \"Ammi, 0300-1234567\".")
        line.substring(0, k).trim() to parsePhone(line.substring(k + 1), "Contact line ${i + 1}")
    }
    if (contacts.isEmpty()) fail("Add at least one emergency contact.")
    val pen = v["pen"] == "true"
    val worst = list.firstOrNull()
    val warn = warnings(list)
    val card = buildString {
        appendLine("ALLERGY AND EMERGENCY CARD")
        appendLine("Name: $name")
        appendLine("Blood group: ${v["blood"] ?: "Not known"}")
        appendLine()
        appendLine("ALLERGIES")
        if (list.isEmpty()) appendLine("No known allergies")
        list.forEach { a -> appendLine((if (a.level >= 2) "! " else "  ") + a.what + " - " + LEVELS[a.level].let { if (a.level >= 2) it.uppercase() else it } + if (a.reaction.isBlank()) "" else ": ${a.reaction}") }
        warn.forEach { appendLine("  Note: $it") }
        v["medical"]?.trim()?.takeIf { it.isNotEmpty() }?.let { appendLine(); appendLine("Conditions and medicines: $it") }
        if (pen) { appendLine(); appendLine("Carries an adrenaline pen: use it first in a severe reaction, then call 1122.") }
        appendLine()
        appendLine("IN AN EMERGENCY CALL")
        contacts.forEach { (n, p) -> appendLine("$n: $p") }
        append("Rescue 1122 / Edhi ambulance 115")
    }
    Output(
        items = listOf(
            "Most serious allergy" to (worst?.let { "${it.what} (${LEVELS[it.level]})" } ?: "No known allergies"),
            "Allergies" to if (list.isEmpty()) "0" else "${list.size} (" + (3 downTo 0).mapNotNull { l -> list.count { it.level == l }.takeIf { it > 0 }?.let { "$it ${LEVELS[l]}" } }.joinToString(", ") + ")",
            "First emergency contact" to contacts[0].let { "${it.first}, ${it.second}" },
            "Ask before taking" to warn.joinToString("; ").ifEmpty { "No extra drug-family warnings for these allergens" },
            "Adrenaline pen" to when {
                pen -> "Carried"
                list.any { it.level == 3 } -> "Not carried: ask your doctor whether you should carry one"
                else -> "Not carried"
            },
        ),
        text = card,
        columns = listOf("Allergen", "Severity", "Reaction"),
        rows = list.map { listOf(it.what, LEVELS[it.level], it.reaction) },
        note = "Tap Copy result and keep the card as a note, a phone lock-screen photo or a printed slip in your wallet. Show it to every doctor, dentist and pharmacist.",
    )
}
