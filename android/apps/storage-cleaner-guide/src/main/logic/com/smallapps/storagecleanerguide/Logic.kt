package com.smallapps.storagecleanerguide

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

/** gb = size in GB; share = the part you are willing to delete (0..1). */
data class Item(val name: String, val gb: Double, val share: Double) {
    val deletable: Double get() = gb * share
}

/** Android shows storage in decimal units: 1 GB = 1000 MB. */
fun parseSize(s: String, label: String): Double {
    val m = Regex("""^(\d+(?:\.\d+)?)\s*(tb|gb|mb|kb)?$""", RegexOption.IGNORE_CASE).matchEntire(s.trim())
        ?: fail("$label: write the size like 6.2 GB or 850 MB (use a dot for decimals).")
    val n = Num.parse(m.groupValues[1], label, min = 0.0, max = 100000.0)
    return when (m.groupValues[2].lowercase()) { "tb" -> n * 1000; "mb" -> n / 1000; "kb" -> n / 1_000_000; else -> n }
}

fun parseShare(s: String?, label: String): Double {
    val t = s?.trim()?.lowercase().orEmpty()
    if (t.isEmpty() || t == "all") return 1.0
    if (t == "none" || t == "keep") return 0.0
    val m = Regex("""^(\d+(?:\.\d+)?)\s*%$""").matchEntire(t) ?: fail("$label: write how much you would delete as a percent (like 30%), all, or keep.")
    return Num.parse(m.groupValues[1], label, min = 0.0, max = 100.0) / 100
}

fun parseItems(text: String?): List<Item> {
    val lines = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
    if (lines.isEmpty()) fail("List what is using space, like \"WhatsApp videos, 6.2 GB\". Settings > Storage shows the sizes.")
    if (lines.size > 100) fail("Keep 100 items or fewer.")
    return lines.mapIndexed { i, line ->
        val p = line.split(",").map { it.trim() }
        if (p.size !in 2..3 || p[0].isEmpty()) fail("Line ${i + 1}: write name, size, and how much you would delete, like \"Photos, 14 GB, 20%\".")
        Item(p[0], parseSize(p[1], "Line ${i + 1} (${p[0]})"), parseShare(p.getOrNull(2), "Line ${i + 1} (${p[0]})"))
    }
}

/** Where to look, by what the item is called. */
fun tip(name: String): String {
    val n = name.lowercase()
    return when {
        "whatsapp" in n -> "WhatsApp > Settings > Storage and data > Manage storage; sort by size"
        "telegram" in n -> "Telegram > Settings > Data and storage > Storage usage; clear cache"
        "download" in n -> "Files app > Downloads; sort by size (old APKs and PDFs)"
        "photo" in n || "video" in n || "camera" in n || "image" in n -> "Back up first, then delete the phone copies (Google Photos: Free up space)"
        "cache" in n -> "Settings > Apps > the app > Storage > Clear cache (keeps your data)"
        "game" in n -> "Uninstall games you no longer play"
        "app" in n -> "Settings > Apps; uninstall unused apps, clear cache of big ones"
        "music" in n || "audio" in n || "song" in n || "podcast" in n -> "Remove offline downloads in music and podcast apps"
        "system" in n -> "Cannot be deleted"
        else -> "Files app or Settings > Storage; sort by size"
    }
}

fun size(gb: Double): String = when {
    gb >= 1 -> "${Num.fmtSmart(Num.round(gb, 2))} GB"
    gb >= 0.001 -> "${Num.fmtSmart(Num.round(gb * 1000, 0))} MB"
    gb > 0 -> "under 1 MB"
    else -> "0"
}

fun buildSpec() = AppSpec(
    title = "Storage Cleaner Guide",
    tagline = "Find big files to delete",
    fields = listOf(
        Field("total", "Phone storage (GB)", default = "64"),
        Field("free", "Free now (GB)", default = "2.5"),
        Field("target", "I want this much free (GB)", default = "10"),
        Field("items", "What uses space: name, size, how much you'd delete", FieldType.MULTILINE,
            "WhatsApp videos, 6.2 GB\nWhatsApp images, 2.1 GB, 50%\nDownloads, 850 MB\nPhotos and videos (camera), 14 GB, 20%\nApps, 18 GB, 10%\nSystem, 12 GB, keep",
            help = "Sizes from Settings > Storage or the Files app. Add 30% if you'd delete only part of it, or keep. Leave it out to mean all of it."),
    ),
) { v ->
    val total = Num.parse(v["total"], "Phone storage", positive = true, max = 4000.0)
    val free = Num.parse(v["free"], "Free now", min = 0.0, max = 4000.0)
    val target = Num.parse(v["target"], "Wanted free space", min = 0.0, max = 4000.0)
    if (free > total) fail("Free space can't be more than the phone's storage.")
    if (target > total) fail("You can't free more than the phone's whole storage (${size(total)}).")
    val items = parseItems(v["items"])
    val used = total - free
    if (items.sumOf { it.gb } > used * 1.02 + 0.01)
        fail("Your items add up to ${size(items.sumOf { it.gb })}, more than the ${size(used)} in use. One may be counted twice (for example WhatsApp videos inside Videos).")
    val need = maxOf(0.0, target - free)
    // Biggest first, so the fewest things are touched; the last one only as much as still needed.
    val plan = LinkedHashMap<Int, Double>()  // item index -> GB to delete
    var left = need
    for (k in items.indices.filter { items[it].deletable > 0 }.sortedByDescending { items[it].deletable }) {
        if (left <= 1e-9) break
        val take = minOf(items[k].deletable, left); plan[k] = take; left -= take
    }
    val freed = plan.values.sum()
    val most = items.sumOf { it.deletable }
    val biggest = items.maxByOrNull { it.gb }!!
    Output(
        items = listOf(
            "Plan" to when {
                need == 0.0 -> "Nothing to delete: you already have ${size(free)} free"
                plan.isEmpty() -> "Nothing you listed is marked to delete; change keep to a percent on some items"
                else -> plan.entries.joinToString(", then ") { (k, g) -> val i = items[k]; if (g >= i.deletable - 1e-9 && i.share == 1.0) "delete ${i.name} (${size(g)})" else "${size(g)} of ${i.name}" }.replaceFirstChar { it.uppercase() }
            },
            "Need to free" to size(need),
            "Free after the plan" to "${size(free + freed)} of ${size(total)} (${Num.pct((free + freed) * 100 / total, 1)})",
            "Most you could free" to size(most) + if (left > 1e-9) ", short by ${size(left)}: move photos and videos to a computer, USB drive or cloud" else "",
            "Biggest space user" to "${biggest.name}, ${size(biggest.gb)} (${Num.pct(biggest.gb * 100 / total, 1)} of the phone)",
        ),
        columns = listOf("Item", "Size", "Of phone", "You'd delete", "Plan", "Where to look"),
        rows = items.indices.sortedByDescending { items[it].gb }.map { k -> val i = items[k]
            listOf(i.name, size(i.gb), Num.pct(i.gb * 100 / total, 1), size(i.deletable), plan[k]?.let { "Delete ${size(it)}" } ?: "Keep", tip(i.name))
        },
        note = "Android does not let this app look through your files, so type the sizes your phone shows. 1 GB = 1000 MB, as Android counts. Phones slow down when nearly full; keeping about 10% free helps. Back up photos before deleting them.",
    )
}
