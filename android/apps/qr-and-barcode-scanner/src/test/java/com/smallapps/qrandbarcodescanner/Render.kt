package com.smallapps.qrandbarcodescanner

import java.util.Random
import kotlin.math.cos
import kotlin.math.sin

/** Test helper: draws codes into luminance images, the way a camera frame's Y plane holds them. */
object Render {
    /**
     * A [w] x [h] image with the QR grid [m] drawn [px] pixels per module, turned [angleDeg] about the point
     * ([cx], [cy]), seen with the camera tilted by [keystone] (a true perspective: the top of the code nearer, so larger), with light
     * falling off from left to right by [gradient] and random noise of +-[noise].
     */
    fun qr(m: Array<BooleanArray>, px: Double, angleDeg: Double = 0.0, w: Int = 0, h: Int = 0, cx: Double = -1.0, cy: Double = -1.0,
           keystone: Double = 0.0, gradient: Int = 0, noise: Int = 0, seed: Long = 1): Triple<ByteArray, Int, Int> {
        val n = m.size
        val side = ((n + 8) * px * 1.5).toInt()
        val width = if (w > 0) w else side
        val height = if (h > 0) h else side
        val ox = if (cx >= 0) cx else width / 2.0
        val oy = if (cy >= 0) cy else height / 2.0
        val a = Math.toRadians(angleDeg)
        val rnd = Random(seed)
        val out = ByteArray(width * height)
        val half = height / 2.0
        for (y in 0 until height) for (x in 0 until width) {
            // A camera tilted about the horizontal axis: (x, y) on the page is seen at (x, y) / (1 + k y / half).
            val f = 1 - keystone * (y + 0.5 - oy) / half
            val ry = (y + 0.5 - oy) / f
            val rx = (x + 0.5 - ox) / f
            // Undo the turn, then to module units with the symbol's centre at n / 2.
            val u = (rx * cos(a) + ry * sin(a)) / px + n / 2.0
            val v = (-rx * sin(a) + ry * cos(a)) / px + n / 2.0
            val dark = u >= 0 && v >= 0 && u < n && v < n && m[v.toInt()][u.toInt()]
            val light = 225 - gradient * x / width
            var lum = if (dark) 35 else light
            if (noise > 0) lum += rnd.nextInt(2 * noise + 1) - noise
            out[y * width + x] = lum.coerceIn(0, 255).toByte()
        }
        return Triple(out, width, height)
    }

    // The standard L-set bit patterns (GS1 General Specifications, figure 5.1.3.2-1); R = complement of L, G = R reversed.
    private val L = arrayOf("0001101", "0011001", "0010011", "0111101", "0100011", "0110001", "0101111", "0111011", "0110111", "0001011")
    private fun r(d: Int) = L[d].map { if (it == '0') '1' else '0' }.joinToString("")
    private fun g(d: Int) = r(d).reversed()
    private val FIRST = arrayOf("LLLLLL", "LLGLGG", "LLGGLG", "LLGGGL", "LGLLGG", "LGGLLG", "LGGGLL", "LGLGLG", "LGLGGL", "LGGLGL")

    /** The modules (1 = bar) of an EAN-13 (13 digits) or EAN-8 (8 digits) symbol, guards included. */
    fun eanModules(code: String): String {
        val d = code.map { it - '0' }
        val sb = StringBuilder("101")
        if (code.length == 13) {
            for (i in 1..6) sb.append(if (FIRST[d[0]][i - 1] == 'L') L[d[i]] else g(d[i]))
            sb.append("01010")
            for (i in 7..12) sb.append(r(d[i]))
        } else {
            for (i in 0..3) sb.append(L[d[i]])
            sb.append("01010")
            for (i in 4..7) sb.append(r(d[i]))
        }
        return sb.append("101").toString()
    }

    /** One scan line across the bars: [px] pixels per module, 12 light modules each side, blurred over 3 pixels. */
    fun line(modules: String, px: Double, noise: Int = 0, seed: Long = 2): IntArray {
        val total = modules.length + 24
        val raw = IntArray((total * px).toInt()) { i ->
            val k = (i / px).toInt() - 12
            if (k in modules.indices && modules[k] == '1') 30 else 220
        }
        val rnd = Random(seed)
        return IntArray(raw.size) { i ->
            val avg = (raw[maxOf(0, i - 1)] + raw[i] + raw[minOf(raw.size - 1, i + 1)]) / 3
            (avg + if (noise > 0) rnd.nextInt(2 * noise + 1) - noise else 0).coerceIn(0, 255)
        }
    }

    /** A [w] x [h] frame with bars running top to bottom ([vertical] false) or left to right. */
    fun barcodeFrame(modules: String, px: Double, w: Int, h: Int, vertical: Boolean): ByteArray {
        val l = line(modules, px)
        val out = ByteArray(w * h) { 200.toByte() }
        for (y in 0 until h) for (x in 0 until w) {
            val along = if (vertical) y else x
            val off = (if (vertical) h else w) / 2 - l.size / 2
            val i = along - off
            if (i in l.indices) out[y * w + x] = l[i].toByte()
        }
        return out
    }
}
