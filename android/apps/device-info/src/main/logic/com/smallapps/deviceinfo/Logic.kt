package com.smallapps.deviceinfo

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import kotlin.math.sqrt

/** Android version name for an API level (developer.android.com, "Android API levels"). */
fun androidName(sdk: Int): String = when (sdk) {
    21 -> "Android 5.0 Lollipop"; 22 -> "Android 5.1 Lollipop"; 23 -> "Android 6.0 Marshmallow"
    24 -> "Android 7.0 Nougat"; 25 -> "Android 7.1 Nougat"; 26 -> "Android 8.0 Oreo"; 27 -> "Android 8.1 Oreo"
    28 -> "Android 9 Pie"; 29 -> "Android 10"; 30 -> "Android 11"; 31 -> "Android 12"; 32 -> "Android 12L"
    33 -> "Android 13"; 34 -> "Android 14"; 35 -> "Android 15"; 36 -> "Android 16"
    else -> if (sdk > 36) "Newer than Android 16" else "Older Android"
} + " (API $sdk)"

/** Bytes in decimal units, as Android's own storage settings show them (1 GB = 1,000,000,000 bytes). */
fun size(bytes: Long): String = when {
    bytes < 0 -> "—"
    bytes >= 1_000_000_000_000L -> "${Num.fmt(bytes / 1e12, 2)} TB"
    bytes >= 1_000_000_000L -> "${Num.fmt(bytes / 1e9, 1)} GB"
    bytes >= 1_000_000L -> "${Num.fmt(bytes / 1e6, 0)} MB"
    else -> "${Num.fmt(bytes / 1e3, 0)} KB"
}

/** Screen diagonal in inches from its size in pixels and its pixels per inch on each axis. */
fun diagonalInches(wPx: Int, hPx: Int, xdpi: Double, ydpi: Double): Double? {
    if (wPx <= 0 || hPx <= 0 || xdpi < 50 || ydpi < 50) return null
    val w = wPx / xdpi; val h = hPx / ydpi
    return sqrt(w * w + h * h)
}

/** Percent of storage in use. */
fun usedPercent(total: Long, free: Long): Double? = if (total <= 0 || free < 0 || free > total) null else (total - free) * 100.0 / total

/** "2 h 22 min" for a number of minutes. */
fun hoursMinutes(minutes: Double): String {
    val m = Math.floor(minutes).toLong()
    return if (m < 60) "$m min" else "${m / 60} h ${m % 60} min"
}

fun buildSpec() = AppSpec(
    title = "Device Info",
    tagline = "Phone model, OS and storage",
    fields = listOf(
        Field("total", "Storage size (GB)", default = "128", help = "Tap \"Fill in this phone's storage\" above, or type it from Settings > Storage."),
        Field("free", "Free now (GB)", default = "23.5"),
        Field("keep", "Keep free for updates and apps (GB)", default = "5", help = "Phones slow down and updates fail when storage is nearly full."),
        Field("photo", "Size of one photo (MB)", default = "3", help = "Example: about 2 to 5 MB for phone camera photos; check one of yours in Gallery > Details."),
        Field("video", "Video per minute (MB)", default = "130", help = "Example: about 130 MB a minute for 1080p, 350 or more for 4K. Check a recent clip's size."),
    ),
) { v ->
    val total = Num.parse(v["total"], "the storage size", positive = true, max = 4096.0)
    val free = Num.parse(v["free"], "the free space", 0.0, 4096.0)
    if (free > total) fail("Free space cannot be more than the storage size.")
    val keep = Num.parse(v["keep"], "the space to keep free", 0.0, 4096.0)
    val photo = Num.parse(v["photo"], "the photo size", positive = true, max = 1000.0)
    val video = Num.parse(v["video"], "the video size per minute", positive = true, max = 10_000.0)
    val usable = maxOf(0.0, free - keep) * 1000 // MB
    val used = (total - free) / total * 100
    Output(
        items = listOf(
            "Room for photos" to "${Num.fmt(Math.floor(usable / photo), 0)} photos",
            "Room for video" to hoursMinutes(usable / video),
            "Space you can fill" to "${Num.fmt(usable / 1000, 1)} GB (after keeping ${Num.fmtSmart(keep)} GB free)",
            "Storage used" to "${Num.pct(used, 0)} (${Num.fmt(total - free, 1)} of ${Num.fmtSmart(total)} GB)",
            "Status" to when {
                free == 0.0 -> "Full: free up space before saving anything"
                free <= keep -> "Below your ${Num.fmtSmart(keep)} GB reserve: free up space before saving more"
                free / total < 0.1 -> "Under 10% free: getting full"
                else -> "OK"
            },
        ),
        note = "GB here means 1,000 MB, as Android's Settings show it. The live card above reads this phone's model, Android version, " +
            "screen and the storage for apps and files (the system's own part is not counted, so it is less than the size on the box).",
    )
}
