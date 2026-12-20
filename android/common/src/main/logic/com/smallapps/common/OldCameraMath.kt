package com.smallapps.common

import java.util.Locale
import kotlin.math.abs

/**
 * Pure helpers for apps that show the camera through the old android.hardware.Camera API (see OldCamera):
 * how far to turn the preview, which preview size to ask for, and zoom steps. Tested on the JVM.
 */
object OldCameraMath {
    /**
     * Degrees to pass to Camera.setDisplayOrientation, from the camera's mounting angle ([sensorDegrees],
     * CameraInfo.orientation) and the screen's rotation ([displayDegrees]: 0, 90, 180 or 270). This is the
     * calculation given in the Android documentation of setDisplayOrientation; a front camera is mirrored.
     */
    fun displayOrientation(sensorDegrees: Int, displayDegrees: Int, front: Boolean = false): Int {
        require(sensorDegrees % 90 == 0 && displayDegrees % 90 == 0) { "angles must be multiples of 90" }
        val s = ((sensorDegrees % 360) + 360) % 360
        val d = ((displayDegrees % 360) + 360) % 360
        return if (front) (360 - (s + d) % 360) % 360 else (s - d + 360) % 360
    }

    /**
     * The preview size (width, height as the camera reports them) whose pixel count is nearest to
     * [targetW] x [targetH] without going over [maxW] x [maxH]; on a tie, the one closer to the target's shape.
     * Null when the camera lists no size that fits.
     */
    fun choosePreviewSize(sizes: List<Pair<Int, Int>>, targetW: Int, targetH: Int, maxW: Int = 1920, maxH: Int = 1080): Pair<Int, Int>? {
        val target = targetW.toLong() * targetH
        val aspect = targetW.toDouble() / targetH
        return sizes.filter { (w, h) -> w in 1..maxW && h in 1..maxH }
            .minWithOrNull(compareBy<Pair<Int, Int>>({ abs(it.first.toLong() * it.second - target) }, { abs(it.first.toDouble() / it.second - aspect) }))
    }

    /** The index in [ratios] (zoom ratios x 100, as Camera.Parameters.getZoomRatios gives them) nearest to [times] x. */
    fun zoomIndex(ratios: List<Int>, times: Double): Int {
        require(ratios.isNotEmpty()) { "no zoom ratios" }
        return ratios.indices.minByOrNull { abs(ratios[it] - times * 100) }!!
    }

    /** "1×", "2.5×", "10×" from a ratio x 100. */
    fun zoomText(ratioTimes100: Int): String {
        val r = ratioTimes100 / 100.0
        val s = if (abs(r - Math.round(r)) < 0.05) String.format(Locale.US, "%d", Math.round(r)) else String.format(Locale.US, "%.1f", r)
        return "$s×"
    }
}
