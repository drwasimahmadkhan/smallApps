package com.smallapps.wifiqrshare

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Output
import com.smallapps.common.fail

val SECURITY = listOf("WPA/WPA2 (most home routers)", "WPA3 only", "WEP (very old routers)", "No password (open network)")
private val TYPE = listOf("WPA", "SAE", "WEP", "nopass")

/**
 * Escapes a value for the Wi-Fi QR format used by phone cameras (the ZXing "WIFI:" format):
 * backslash, semicolon, comma, colon and double quote get a backslash in front. Values are not put
 * in quotes: Android's Wi-Fi QR reader adds them itself, and a quoted 64-hex-digit key would break.
 */
fun wifiEscape(s: String): String = buildString { s.forEach { c -> if (c in "\\;,:\"") append('\\'); append(c) } }

private val hex = Regex("^[0-9A-Fa-f]+$")

/** Checks the password against what the security type allows (IEEE 802.11 key rules). */
fun checkPassword(type: String, pass: String) {
    when (type) {
        "WPA", "SAE" -> {
            if (pass.isEmpty()) fail("Type the Wi-Fi password, or choose \"No password\" for an open network.")
            if (pass.length == 64 && hex.matches(pass)) return
            if (type == "WPA" && pass.any { it.code !in 32..126 }) fail("A WPA/WPA2 password uses only plain keyboard letters, digits and symbols.")
            if (pass.length < 8) fail("A WPA password has at least 8 characters; this one has ${pass.length}. Check it on the router sticker.")
            if (type == "WPA" && pass.length > 63) fail("A WPA/WPA2 password has at most 63 characters; this one has ${pass.length}.")
            if (type == "SAE" && pass.length > 128) fail("A WPA3 password this long (${pass.length} characters) is not accepted by most devices; 128 is a safe maximum.")
        }
        "WEP" -> {
            val ok = (pass.length in listOf(5, 13) && pass.all { it.code in 32..126 }) || (pass.length in listOf(10, 26) && hex.matches(pass))
            if (!ok) fail("A WEP key is 5 or 13 characters, or 10 or 26 hex digits (0-9, A-F).")
        }
        "nopass" -> if (pass.isNotEmpty()) fail("An open network has no password. Clear the password box, or choose WPA/WPA2.")
    }
}

data class WifiCode(val payload: String, val shown: String, val type: String, val code: QrCode)

/** Builds the Wi-Fi text and its QR code. [shown] is the same text with the password hidden. */
fun wifiCode(v: Map<String, String>): WifiCode {
    val ssid = v["ssid"].orEmpty()
    if (ssid.isBlank()) fail("Type the Wi-Fi network name exactly as phones show it.")
    val ssidBytes = ssid.toByteArray(Charsets.UTF_8).size
    if (ssidBytes > 32) fail("A Wi-Fi network name is at most 32 bytes; this one is $ssidBytes.")
    val i = SECURITY.indexOf(v["security"])
    if (i < 0) fail("Choose the security type.")
    val type = TYPE[i]
    val pass = v["password"].orEmpty()
    checkPassword(type, pass)
    val hidden = v["hidden"] == "true"
    fun build(p: String) = "WIFI:T:$type;S:${wifiEscape(ssid)};" + (if (type == "nopass") "" else "P:$p;") + (if (hidden) "H:true;" else "") + ";"
    val payload = build(wifiEscape(pass))
    val code = Qr.encode(payload.toByteArray(Charsets.UTF_8), Ecc.M)
    return WifiCode(payload, build("•".repeat(8)), type, code)
}

fun describe(w: WifiCode, v: Map<String, String>): Output {
    val notes = ArrayList<String>()
    notes += "Guests point their phone camera at the code above (iPhone camera, Google Lens, or Wi-Fi settings on Android 10 and later) and tap to join."
    if (w.type == "SAE") notes += "Some older phones and scanners do not know WPA3 codes; if a guest cannot join, choose WPA/WPA2 when your router runs both."
    if (w.type == "WEP") notes += "WEP is easy to break; switch the router to WPA2 or WPA3 if you can."
    if (v["hidden"] == "true") notes += "Hidden network: the code tells phones to look for it by name."
    val ssid = v["ssid"].orEmpty()
    if (ssid != ssid.trim()) notes += "The network name starts or ends with a space; it must match the router's name exactly, spaces included."
    notes += "The code holds your password: show it only to people you would tell the password to. The password is hidden in the text below and in Copy result."
    return Output(
        items = listOf(
            "Network" to v["ssid"].orEmpty(),
            "Security" to when (w.type) { "nopass" -> "Open, no password"; "SAE" -> "WPA3 (SAE)"; else -> w.type },
            "Password" to if (w.type == "nopass") "None" else "${v["password"].orEmpty().length} characters (hidden)",
            "QR code" to "Version ${w.code.version}, ${w.code.size} × ${w.code.size} squares",
            "Text in the code" to "${w.payload.toByteArray(Charsets.UTF_8).size} bytes, error correction M (survives about 15% damage)",
        ),
        text = w.shown,
        note = notes.joinToString(" "),
    )
}

fun buildSpec() = AppSpec(
    title = "Wi‑Fi QR Share",
    tagline = "Share Wi-Fi via QR",
    fields = listOf(
        Field("ssid", "Network name (SSID)", FieldType.TEXT, "Home WiFi", help = "Exactly as it shows in the Wi-Fi list, capitals included."),
        Field("password", "Password", FieldType.TEXT, "khan2026!", help = "Kept only on this phone."),
        Field("security", "Security", FieldType.SELECT, SECURITY[0], options = SECURITY),
        Field("hidden", "Hidden network (does not show in the Wi-Fi list)", FieldType.CHECK, "false"),
    ),
) { v -> describe(wifiCode(v), v) }
