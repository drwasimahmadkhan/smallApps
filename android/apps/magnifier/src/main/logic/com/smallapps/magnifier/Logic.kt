package com.smallapps.magnifier

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import kotlin.math.tan

/*
 * How much bigger small print looks through the phone. The camera sees a strip of the page
 * 2 x distance x tan(view angle / 2) wide, divided by the zoom; the screen shows that strip across
 * the picture's width. Magnification = picture width on screen / page width seen.
 * 1 point (pt) = 1/72 inch = 0.3528 mm, the unit print sizes are given in.
 */

const val MM_PER_PT = 25.4 / 72

/** Width of the page the camera sees, in mm, at [distanceMm] with [zoom] and a view angle of [angleDeg]. */
fun pageWidthSeen(distanceMm: Double, angleDeg: Double, zoom: Double): Double =
    2 * distanceMm * tan(Math.toRadians(angleDeg / 2)) / zoom

/** How many times bigger the page looks on a picture [screenMm] wide. */
fun magnification(distanceMm: Double, angleDeg: Double, zoom: Double, screenMm: Double): Double =
    screenMm / pageWidthSeen(distanceMm, angleDeg, zoom)

/** The zoom that makes [textPt] print look like [wantPt] at [distanceMm]. */
fun zoomNeeded(textPt: Double, wantPt: Double, distanceMm: Double, angleDeg: Double, screenMm: Double): Double =
    wantPt / textPt * 2 * distanceMm * tan(Math.toRadians(angleDeg / 2)) / screenMm

/** The distance (mm) at which [zoom] makes [textPt] print look like [wantPt]. */
fun distanceNeeded(textPt: Double, wantPt: Double, zoom: Double, angleDeg: Double, screenMm: Double): Double =
    screenMm * zoom * textPt / (wantPt * 2 * tan(Math.toRadians(angleDeg / 2)))

/** Physical width in mm of [px] screen pixels at [dpi] pixels per inch. */
fun screenMm(px: Int, dpi: Float): Double {
    if (px <= 0 || dpi <= 0f) fail("The screen size could not be read.")
    return px / dpi.toDouble() * 25.4
}

/**
 * The next zoom step up (or down) from [current] among the camera's [ratios] (x 100): the first ratio at least
 * 25% larger (or smaller), so each press makes a visible change; the end of the list when there is none.
 */
fun nextZoom(ratios: List<Int>, current: Int, up: Boolean): Int {
    if (ratios.isEmpty()) return 0
    val i = current.coerceIn(0, ratios.size - 1)
    val now = ratios[i]
    return if (up) (i + 1 until ratios.size).firstOrNull { ratios[it] >= now * 1.25 } ?: (ratios.size - 1)
    else (i - 1 downTo 0).firstOrNull { ratios[it] * 1.25 <= now } ?: 0
}

fun buildSpec() = AppSpec(
    title = "Magnifier",
    tagline = "Zoom with the camera",
    fields = listOf(
        Field("text", "Text size on the page (pt)", default = "7",
            help = "Medicine leaflets and receipts are often 6 to 8 pt. Measure: 10 pt capital letters are about 2.5 mm tall."),
        Field("want", "Size you read easily (pt)", default = "14"),
        Field("distance", "Phone to page (cm)", default = "12"),
        Field("zoom", "Camera zoom (×)", default = "2"),
        Field("angle", "Camera view across the picture's width (degrees)", default = "50",
            help = "\"Use this phone's figures\" above fills this, the zoom and the picture width from the camera."),
        Field("screen", "Picture width on screen (mm)", default = "62"),
        Field("focus", "Closest the camera can focus (cm)", default = "10",
            help = "Move the phone towards the page until the letters blur: that distance. Many phones blur closer than about 8 to 10 cm."),
    ),
) { v ->
    val text = Num.parse(v["text"], "the text size", 2.0, 72.0)
    val want = Num.parse(v["want"], "the size you read easily", 4.0, 200.0)
    val dCm = Num.parse(v["distance"], "the distance to the page", 2.0, 100.0)
    val zoom = Num.parse(v["zoom"], "the camera zoom", 1.0, 100.0)
    val angle = Num.parse(v["angle"], "the camera view angle", 10.0, 120.0)
    val screen = Num.parse(v["screen"], "the picture width", 20.0, 400.0)
    val focus = Num.parse(v["focus"], "the closest focus distance", 1.0, 50.0)
    val d = dCm * 10
    val m = magnification(d, angle, zoom, screen)
    val need = zoomNeeded(text, want, d, angle, screen)
    val hold = distanceNeeded(text, want, zoom, angle, screen) / 10
    val zoomLine = when {
        need <= 1.0 -> "No zoom needed: at 1× it already looks like ${Num.fmt(text * magnification(d, angle, 1.0, screen), 0)} pt"
        need > 100 -> "More than 100×: hold the phone closer"
        else -> "${Num.fmt(need, 1)}×"
    }
    val holdLine = when {
        hold < focus -> "${Num.fmt(hold, 1)} cm, closer than the camera can focus (${Num.fmtSmart(focus)} cm): use more zoom instead"
        hold > 100 -> "Over a metre: use less zoom"
        else -> "${Num.fmt(hold, 1)} cm"
    }
    val notes = ArrayList<String>()
    if (d < focus * 10) notes += "At ${Num.fmtSmart(dCm)} cm the camera may not focus (closest ${Num.fmtSmart(focus)} cm): hold it a little further and zoom in."
    notes += "Figures are approximate: phones crop the camera picture a little, and screens report their size roughly."
    Output(
        items = listOf(
            "Magnification on screen" to "${Num.fmt(m, 1)}×",
            "${Num.fmtSmart(text)} pt print looks like" to "${Num.fmt(text * m, 0)} pt (${Num.fmt(text * m * MM_PER_PT, 1)} mm letters)",
            "Width of page you see" to "${Num.fmt(pageWidthSeen(d, angle, zoom) / 10, 1)} cm",
            "Zoom for ${Num.fmtSmart(want)} pt at ${Num.fmtSmart(dCm)} cm" to zoomLine,
            "Or, at ${Num.fmtSmart(zoom)}×, hold the phone at" to holdLine,
        ),
        columns = listOf("Zoom", "Magnification", "${Num.fmtSmart(text)} pt looks like", "Page width seen"),
        rows = listOf(1.0, 2.0, 3.0, 4.0, 6.0, 8.0).map { z ->
            val mz = magnification(d, angle, z, screen)
            listOf("${Num.fmtSmart(z)}×", "${Num.fmt(mz, 1)}×", "${Num.fmt(text * mz, 0)} pt", "${Num.fmt(pageWidthSeen(d, angle, z) / 10, 1)} cm")
        },
        note = notes.joinToString(" "),
    )
}
