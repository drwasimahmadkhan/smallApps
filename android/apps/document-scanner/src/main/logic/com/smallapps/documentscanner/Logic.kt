package com.smallapps.documentscanner

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail
import java.io.ByteArrayOutputStream
import java.util.Locale
import kotlin.math.abs
import kotlin.math.ceil
import kotlin.math.hypot
import kotlin.math.max
import kotlin.math.min
import kotlin.math.roundToInt
import kotlin.math.sqrt

/** A point in picture pixels (x to the right, y down). */
data class Pt(val x: Double, val y: Double)

/** Paper sizes in millimetres (portrait), from ISO 216 (A4, A5), ANSI (Letter, Legal) and ISO/IEC 7810 ID-1 (bank and ID cards). */
enum class Paper(val label: String, val wMm: Double, val hMm: Double) {
    A4("A4 (210 × 297 mm)", 210.0, 297.0),
    LETTER("Letter (8.5 × 11 in)", 215.9, 279.4),
    LEGAL("Legal (8.5 × 14 in)", 215.9, 355.6),
    A5("A5 (148 × 210 mm)", 148.0, 210.0),
    CARD("ID card (85.6 × 54 mm)", 53.98, 85.6);

    companion object {
        fun of(label: String?): Paper = values().firstOrNull { it.label == label } ?: fail("Choose a paper size from the list.")
    }
}

const val MODE_COLOUR = "Colour"
const val MODE_GREY = "Greyscale"
const val MODE_BW = "Black and white (text)"

/** Longest side, in pixels, of a page this app saves (about 212 dpi on A4), so a page fits in a phone's memory. */
const val MAX_PAGE_SIDE = 2480

/** Most pages one PDF may hold here (each page is held in memory while the PDF is written). */
const val MAX_PAGES = 60

/** Pure geometry for finding and flattening a page in a photo. */
object Geometry {
    private fun cross(o: Pt, a: Pt, b: Pt) = (a.x - o.x) * (b.y - o.y) - (a.y - o.y) * (b.x - o.x)

    /** Area of a simple polygon (shoelace formula), always positive. */
    fun area(p: List<Pt>): Double {
        var s = 0.0
        for (i in p.indices) { val a = p[i]; val b = p[(i + 1) % p.size]; s += a.x * b.y - b.x * a.y }
        return abs(s) / 2
    }

    /** True when the polygon turns the same way at every corner (no dent, no crossing, no three corners in a line). */
    fun isConvex(p: List<Pt>): Boolean {
        if (p.size < 3) return false
        var sign = 0
        for (i in p.indices) {
            val c = cross(p[i], p[(i + 1) % p.size], p[(i + 2) % p.size])
            if (abs(c) < 1e-9) return false
            val s = if (c > 0) 1 else -1
            if (sign == 0) sign = s else if (s != sign) return false
        }
        // A star (self-crossing) polygon also turns one way at each corner; its angles then add up to more than 360°.
        var turn = 0.0
        for (i in p.indices) {
            val a = p[i]; val b = p[(i + 1) % p.size]; val c = p[(i + 2) % p.size]
            turn += Math.atan2(cross(a, b, c), (b.x - a.x) * (c.x - b.x) + (b.y - a.y) * (c.y - b.y))
        }
        return abs(abs(turn) - 2 * Math.PI) < 1e-6
    }

    /** Four corners in the order top-left, top-right, bottom-right, bottom-left (clockwise on screen). */
    fun order(q: List<Pt>): List<Pt> {
        require(q.size == 4) { "four corners" }
        val cx = q.sumOf { it.x } / 4; val cy = q.sumOf { it.y } / 4
        // With y pointing down, a rising angle goes clockwise on screen.
        val round = q.sortedBy { Math.atan2(it.y - cy, it.x - cx) }
        val first = round.indices.minByOrNull { round[it].x + round[it].y }!!
        return List(4) { round[(first + it) % 4] }
    }

    /**
     * The 3×3 perspective transform (row by row, last entry 1) that sends each of the four [from] points to the
     * matching [to] point: the eight unknowns come from two equations per pair, solved by Gaussian elimination.
     */
    fun homography(from: List<Pt>, to: List<Pt>): DoubleArray {
        require(from.size == 4 && to.size == 4) { "four point pairs" }
        val a = Array(8) { DoubleArray(9) }
        for (i in 0 until 4) {
            val (x, y) = from[i]; val (u, v) = to[i]
            a[2 * i] = doubleArrayOf(x, y, 1.0, 0.0, 0.0, 0.0, -u * x, -u * y, u)
            a[2 * i + 1] = doubleArrayOf(0.0, 0.0, 0.0, x, y, 1.0, -v * x, -v * y, v)
        }
        for (c in 0 until 8) {
            val p = (c until 8).maxByOrNull { abs(a[it][c]) }!!
            if (abs(a[p][c]) < 1e-10) fail("The four corners must not lie in a line. Drag them to the page's corners.")
            val t = a[c]; a[c] = a[p]; a[p] = t
            for (r in 0 until 8) if (r != c) {
                val f = a[r][c] / a[c][c]
                if (f != 0.0) for (k in c..8) a[r][k] -= f * a[c][k]
            }
        }
        return DoubleArray(9) { if (it == 8) 1.0 else a[it][8] / a[it][it] }
    }

    fun apply(h: DoubleArray, p: Pt): Pt {
        val w = h[6] * p.x + h[7] * p.y + h[8]
        return Pt((h[0] * p.x + h[1] * p.y + h[2]) / w, (h[3] * p.x + h[4] * p.y + h[5]) / w)
    }

    /** Convex hull (Andrew's monotone chain), counter-clockwise on paper (clockwise on screen); points in a line are dropped. */
    fun convexHull(points: List<Pt>): List<Pt> {
        val s = points.distinct().sortedWith(compareBy({ it.x }, { it.y }))
        if (s.size < 3) return s
        val lower = ArrayList<Pt>(); val upper = ArrayList<Pt>()
        for (p in s) { while (lower.size >= 2 && cross(lower[lower.size - 2], lower.last(), p) <= 0) lower.removeAt(lower.size - 1); lower += p }
        for (p in s.asReversed()) { while (upper.size >= 2 && cross(upper[upper.size - 2], upper.last(), p) <= 0) upper.removeAt(upper.size - 1); upper += p }
        return lower.dropLast(1) + upper.dropLast(1)
    }

    /** The quadrilateral of largest area whose corners are points of the convex [hull]; null with fewer than 4 points. */
    fun largestQuad(hull: List<Pt>): List<Pt>? {
        val h = if (hull.size > 300) List(300) { hull[it * hull.size / 300] } else hull
        val n = h.size
        if (n < 4) return null
        fun tri(a: Int, b: Int, c: Int) = abs(cross(h[a % n], h[b % n], h[c % n])) / 2
        var best = -1.0; var quad: List<Pt>? = null
        for (i in 0 until n) for (k in i + 2 until n) {
            if (i == 0 && k == n - 1) continue
            var bj = -1; var aj = -1.0
            for (j in i + 1 until k) { val t = tri(i, j, k); if (t > aj) { aj = t; bj = j } }
            var bl = -1; var al = -1.0
            for (l in k + 1 until i + n) { val t = tri(k, l, i); if (t > al) { al = t; bl = l } }
            if (bj >= 0 && bl >= 0 && aj + al > best) { best = aj + al; quad = listOf(h[i], h[bj], h[k], h[bl % n]) }
        }
        return quad
    }

    /** Whether [p] is inside (or on the edge of) the convex quadrilateral [q]. */
    fun inside(q: List<Pt>, p: Pt): Boolean {
        var sign = 0
        for (i in 0 until 4) {
            val c = cross(q[i], q[(i + 1) % 4], p)
            if (abs(c) < 1e-12) continue
            val s = if (c > 0) 1 else -1
            if (sign == 0) sign = s else if (s != sign) return false
        }
        return true
    }

    /**
     * A point of a picture [w] × [h] (as stored in the file) in the same picture turned [degrees] clockwise
     * for showing upright (EXIF orientation 6 = 90, 3 = 180, 8 = 270).
     */
    fun turn(p: Pt, w: Double, h: Double, degrees: Int): Pt = when (((degrees % 360) + 360) % 360) {
        0 -> p
        90 -> Pt(h - p.y, p.x)
        180 -> Pt(w - p.x, h - p.y)
        270 -> Pt(p.y, w - p.x)
        else -> fail("Pictures can only be turned in quarter turns.")
    }

    /** The opposite of [turn]: a point of the upright picture back in the file's own pixels ([w] × [h] are the file's sizes). */
    fun unturn(p: Pt, w: Double, h: Double, degrees: Int): Pt = when (((degrees % 360) + 360) % 360) {
        0 -> p
        90 -> Pt(p.y, h - p.x)
        180 -> Pt(w - p.x, h - p.y)
        270 -> Pt(w - p.y, p.x)
        else -> fail("Pictures can only be turned in quarter turns.")
    }

    /**
     * Width and height of the flat page cut from corners [q] (TL, TR, BR, BL): the longer of each pair of opposite
     * sides, scaled down so the long side is at most [maxSide].
     */
    fun flatSize(q: List<Pt>, maxSide: Int = MAX_PAGE_SIDE): Pair<Int, Int> {
        fun d(a: Pt, b: Pt) = hypot(a.x - b.x, a.y - b.y)
        val w = max(d(q[0], q[1]), d(q[3], q[2])); val h = max(d(q[0], q[3]), d(q[1], q[2]))
        if (w < 1 || h < 1) fail("The corners are too close together. Drag them to the page's corners.")
        val s = min(1.0, maxSide / max(w, h))
        return max(1, (w * s).roundToInt()) to max(1, (h * s).roundToInt())
    }
}

/** Pure picture maths on pixel arrays: grey values 0..255, or colours as 0xAARRGGBB. */
object Pixels {
    fun grey(argb: Int): Int = (299 * ((argb shr 16) and 255) + 587 * ((argb shr 8) and 255) + 114 * (argb and 255) + 500) / 1000

    fun greyOf(argb: IntArray) = IntArray(argb.size) { grey(argb[it]) }

    private fun rgb(v: Int) = (0xFF shl 24) or (v shl 16) or (v shl 8) or v

    /** 3×3 average with the picture's edge repeated, which smooths camera noise before thresholding. */
    fun blur3(g: IntArray, w: Int, h: Int): IntArray {
        val out = IntArray(g.size)
        for (y in 0 until h) for (x in 0 until w) {
            var s = 0
            for (dy in -1..1) for (dx in -1..1) s += g[(y + dy).coerceIn(0, h - 1) * w + (x + dx).coerceIn(0, w - 1)]
            out[y * w + x] = (s + 4) / 9
        }
        return out
    }

    /** Otsu's threshold: the grey level t that best splits the picture into dark (≤ t) and light (> t) parts. */
    fun otsu(g: IntArray): Int {
        val hist = LongArray(256); g.forEach { hist[it.coerceIn(0, 255)]++ }
        val total = g.size.toDouble(); val sumAll = (0..255).sumOf { it * hist[it].toDouble() }
        var wB = 0.0; var sumB = 0.0; var best = -1.0; var t = 0
        for (i in 0..255) {
            wB += hist[i]; if (wB == 0.0) continue
            val wF = total - wB; if (wF == 0.0) break
            sumB += i * hist[i].toDouble()
            val mB = sumB / wB; val mF = (sumAll - sumB) / wF
            val between = wB * wF * (mB - mF) * (mB - mF)
            if (between > best) { best = between; t = i }
        }
        return t
    }

    /** The pixels (indexes) of the largest 4-connected region where [on] is true. */
    fun largestRegion(on: BooleanArray, w: Int, h: Int): IntArray {
        val seen = BooleanArray(on.size); val queue = IntArray(on.size)
        var best = IntArray(0)
        for (start in on.indices) {
            if (!on[start] || seen[start]) continue
            var head = 0; var tail = 0
            queue[tail++] = start; seen[start] = true
            while (head < tail) {
                val p = queue[head++]; val x = p % w; val y = p / w
                if (x > 0 && on[p - 1] && !seen[p - 1]) { seen[p - 1] = true; queue[tail++] = p - 1 }
                if (x < w - 1 && on[p + 1] && !seen[p + 1]) { seen[p + 1] = true; queue[tail++] = p + 1 }
                if (y > 0 && on[p - w] && !seen[p - w]) { seen[p - w] = true; queue[tail++] = p - w }
                if (y < h - 1 && on[p + w] && !seen[p + w]) { seen[p + w] = true; queue[tail++] = p + w }
            }
            if (tail > best.size) best = queue.copyOf(tail)
        }
        return best
    }

    /**
     * Finds a page (a light sheet on a darker background) in a small grey picture: blur, Otsu threshold, the largest
     * light region, its convex hull, then the largest quadrilateral on that hull. Returns the corners (TL, TR, BR, BL)
     * or null when no page-like shape stands out (too small, the whole picture, or not convex).
     */
    fun findPage(g: IntArray, w: Int, h: Int): List<Pt>? {
        if (w < 8 || h < 8 || g.size != w * h) return null
        val b = blur3(g, w, h)
        val t = otsu(b)
        val region = largestRegion(BooleanArray(b.size) { b[it] > t }, w, h)
        if (region.size < w * h * 0.10) return null
        // The left- and right-most pixel of the region in each row are enough for its convex hull.
        val left = IntArray(h) { Int.MAX_VALUE }; val right = IntArray(h) { -1 }
        for (p in region) { val x = p % w; val y = p / w; if (x < left[y]) left[y] = x; if (x > right[y]) right[y] = x }
        val edge = ArrayList<Pt>()
        for (y in 0 until h) if (right[y] >= 0) { edge += Pt(left[y].toDouble(), y.toDouble()); edge += Pt(right[y].toDouble(), y.toDouble()) }
        val quad = Geometry.largestQuad(Geometry.convexHull(edge)) ?: return null
        val q = Geometry.order(quad)
        val a = Geometry.area(q)
        if (!Geometry.isConvex(q) || a < w * h * 0.10 || a > (w - 1.0) * (h - 1.0) * 0.97) return null
        return q
    }

    /** Corners a little inside the picture's edges, offered when no page is found, for the user to drag. */
    fun defaultCorners(w: Double, h: Double): List<Pt> {
        val mx = w * 0.08; val my = h * 0.08
        return listOf(Pt(mx, my), Pt(w - mx, my), Pt(w - mx, h - my), Pt(mx, h - my))
    }

    /** One colour sampled between pixels (bilinear), with the picture's edge repeated outside it. */
    fun bilinear(src: IntArray, w: Int, h: Int, x: Double, y: Double): Int {
        val fx = x.coerceIn(0.0, w - 1.0); val fy = y.coerceIn(0.0, h - 1.0)
        val x0 = fx.toInt(); val y0 = fy.toInt(); val x1 = min(x0 + 1, w - 1); val y1 = min(y0 + 1, h - 1)
        val ax = fx - x0; val ay = fy - y0
        val p00 = src[y0 * w + x0]; val p10 = src[y0 * w + x1]; val p01 = src[y1 * w + x0]; val p11 = src[y1 * w + x1]
        var out = 0xFF shl 24
        for (shift in intArrayOf(16, 8, 0)) {
            val top = ((p00 shr shift) and 255) * (1 - ax) + ((p10 shr shift) and 255) * ax
            val bottom = ((p01 shr shift) and 255) * (1 - ax) + ((p11 shr shift) and 255) * ax
            out = out or ((top * (1 - ay) + bottom * ay).roundToInt().coerceIn(0, 255) shl shift)
        }
        return out
    }

    /**
     * The flat page [dw] × [dh] cut from the picture [src] ([sw] × [sh]) between corners [q] (TL, TR, BR, BL in
     * [src]'s pixels): each output pixel is mapped back into the photo by a perspective transform and sampled.
     */
    fun warp(src: IntArray, sw: Int, sh: Int, q: List<Pt>, dw: Int, dh: Int): IntArray {
        val hm = Geometry.homography(listOf(Pt(0.0, 0.0), Pt(dw - 1.0, 0.0), Pt(dw - 1.0, dh - 1.0), Pt(0.0, dh - 1.0)), q)
        val out = IntArray(dw * dh)
        for (y in 0 until dh) for (x in 0 until dw) {
            val p = Geometry.apply(hm, Pt(x.toDouble(), y.toDouble()))
            out[y * dw + x] = bilinear(src, sw, sh, p.x, p.y)
        }
        return out
    }

    /** Colour pixels turned to grey, in place. */
    fun toGrey(px: IntArray) { for (i in px.indices) px[i] = rgb(grey(px[i])) }

    /**
     * Black and white by an adaptive threshold (Bradley and Roth): a pixel turns black when it is more than
     * [percent] % darker than the average of the square around it ([radius] pixels each way), so shadows and
     * uneven light across the page do not turn whole areas black. Works in place on colour pixels.
     */
    fun toBlackWhite(px: IntArray, w: Int, h: Int, radius: Int = max(4, max(w, h) / 32), percent: Int = 12) {
        val g = greyOf(px)
        val sum = IntArray((w + 1) * (h + 1))   // 255 × 2480 × 1754 < 2^31, so an Int is enough
        for (y in 0 until h) {
            var row = 0
            for (x in 0 until w) { row += g[y * w + x]; sum[(y + 1) * (w + 1) + x + 1] = sum[y * (w + 1) + x + 1] + row }
        }
        for (y in 0 until h) for (x in 0 until w) {
            val x0 = max(0, x - radius); val x1 = min(w - 1, x + radius); val y0 = max(0, y - radius); val y1 = min(h - 1, y + radius)
            val count = (x1 - x0 + 1) * (y1 - y0 + 1)
            val s = sum[(y1 + 1) * (w + 1) + x1 + 1] - sum[y0 * (w + 1) + x1 + 1] - sum[(y1 + 1) * (w + 1) + x0] + sum[y0 * (w + 1) + x0]
            px[y * w + x] = if (g[y * w + x].toLong() * count * 100 <= s.toLong() * (100 - percent)) rgb(0) else rgb(255)
        }
    }

    /** Smallest power of two to shrink a [w] × [h] picture by while decoding, so its long side is at most [maxSide]. */
    fun sampleSize(w: Int, h: Int, maxSide: Int): Int {
        require(maxSide > 0) { "maxSide" }
        var s = 1
        while (max(w, h) / s > maxSide) s *= 2
        return s
    }

    /** The camera picture size (width, height) with the most pixels up to [maxPixels]; the smallest one if none fits. */
    fun choosePictureSize(sizes: List<Pair<Int, Int>>, maxPixels: Long = 13_000_000): Pair<Int, Int>? {
        val ok = sizes.filter { it.first > 0 && it.second > 0 }
        return ok.filter { it.first.toLong() * it.second <= maxPixels }.maxByOrNull { it.first.toLong() * it.second }
            ?: ok.minByOrNull { it.first.toLong() * it.second }
    }
}

/** Width, height and colour channels of a JPEG, read from its start-of-frame marker. */
data class JpegInfo(val width: Int, val height: Int, val components: Int)

/** A list of page files in order, with the moves the page list offers. */
object PageOrder {
    fun move(pages: List<String>, index: Int, by: Int): List<String> {
        val to = index + by
        if (index !in pages.indices || to !in pages.indices) return pages
        val m = pages.toMutableList(); val p = m.removeAt(index); m.add(to, p); return m
    }

    fun remove(pages: List<String>, index: Int): List<String> = if (index in pages.indices) pages.filterIndexed { i, _ -> i != index } else pages

    /** The order as saved ("p1.jpg,p2.jpg"), keeping only safe file names. */
    fun decode(s: String?): List<String> = s.orEmpty().split(',').map { it.trim() }.filter { Regex("""^[A-Za-z0-9_]+\.jpg$""").matches(it) }.distinct()
    fun encode(pages: List<String>) = pages.joinToString(",")
}

/** One page of the PDF: a JPEG picture placed on paper of [pageW] × [pageH] points (1/72 inch) with a margin. */
class PdfImagePage(val jpeg: ByteArray, val pageW: Double, val pageH: Double, val marginPt: Double = 0.0)

/** Writes a PDF of JPEG pictures, one per page, in plain Kotlin (no Android PDF API needed). */
object PdfWriter {
    fun jpegInfo(b: ByteArray): JpegInfo? {
        if (b.size < 4 || (b[0].toInt() and 255) != 0xFF || (b[1].toInt() and 255) != 0xD8) return null
        var i = 2
        while (i + 3 < b.size) {
            if ((b[i].toInt() and 255) != 0xFF) return null
            val m = b[i + 1].toInt() and 255
            if (m == 0xFF) { i++; continue }
            if (m == 0xD8 || m == 0x01 || m in 0xD0..0xD7) { i += 2; continue }
            if (m == 0xD9 || m == 0xDA) return null
            val len = ((b[i + 2].toInt() and 255) shl 8) or (b[i + 3].toInt() and 255)
            if (len < 2) return null
            if (m in 0xC0..0xCF && m != 0xC4 && m != 0xC8 && m != 0xCC) {
                if (i + 9 >= b.size) return null
                val h = ((b[i + 5].toInt() and 255) shl 8) or (b[i + 6].toInt() and 255)
                val w = ((b[i + 7].toInt() and 255) shl 8) or (b[i + 8].toInt() and 255)
                val c = b[i + 9].toInt() and 255
                return if (w > 0 && h > 0) JpegInfo(w, h, c) else null
            }
            i += 2 + len
        }
        return null
    }

    /** Paper size in points for a page picture: the paper turned to landscape when the picture is wider than tall. */
    fun pageSize(paper: Paper, imgW: Int, imgH: Int): Pair<Double, Double> {
        val w = paper.wMm / 25.4 * 72; val h = paper.hMm / 25.4 * 72
        return if ((imgW > imgH) == (w > h)) w to h else h to w
    }

    /** Where the picture goes on the page: x, y (from the bottom left), width, height in points, fitted inside the margins and centred. */
    fun place(imgW: Int, imgH: Int, pageW: Double, pageH: Double, margin: Double): DoubleArray {
        val aw = pageW - 2 * margin; val ah = pageH - 2 * margin
        if (aw <= 0 || ah <= 0) fail("The margin is too wide for the paper.")
        val s = min(aw / imgW, ah / imgH)
        val w = imgW * s; val h = imgH * s
        return doubleArrayOf((pageW - w) / 2, (pageH - h) / 2, w, h)
    }

    private fun n(v: Double) = String.format(Locale.US, "%.2f", v).trimEnd('0').trimEnd('.')

    /** A PDF text string: plain ASCII in (brackets) with \, ( and ) escaped, anything else as UTF-16 in <FEFF…>. */
    fun pdfString(s: String): String {
        val clean = s.filter { it >= ' ' }
        if (clean.all { it.code < 127 }) return "(" + clean.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)") + ")"
        return "<FEFF" + clean.map { String.format(Locale.US, "%04X", it.code) }.joinToString("") + ">"
    }

    /** The whole PDF file. [created] is "YYYYMMDDHHmmSS" for the document's creation date. */
    fun build(pages: List<PdfImagePage>, title: String, created: String): ByteArray {
        if (pages.isEmpty()) fail("Scan at least one page first.")
        if (pages.size > MAX_PAGES) fail("A PDF here can hold at most $MAX_PAGES pages. Save these as two PDFs.")
        if (!Regex("""^\d{14}$""").matches(created)) fail("The creation time must be 14 digits, YYYYMMDDHHmmSS.")
        val out = ByteArrayOutputStream()
        val offsets = ArrayList<Int>()
        fun w(s: String) = out.write(s.toByteArray(Charsets.ISO_8859_1))
        fun obj(num: Int, body: () -> Unit) { while (offsets.size < num) offsets += 0; offsets[num - 1] = out.size(); w("$num 0 obj\n"); body(); w("\nendobj\n") }
        w("%PDF-1.4\n%\u00E2\u00E3\u00CF\u00D3\n")
        val count = pages.size
        obj(1) { w("<< /Type /Catalog /Pages 2 0 R >>") }
        obj(2) { w("<< /Type /Pages /Kids [" + (0 until count).joinToString(" ") { "${4 + 3 * it} 0 R" } + "] /Count $count >>") }
        obj(3) { w("<< /Title ${pdfString(title.take(200))} /Producer (smallApps Document Scanner) /CreationDate (D:$created) >>") }
        pages.forEachIndexed { i, p ->
            val info = jpegInfo(p.jpeg) ?: fail("Page ${i + 1} is not a readable JPEG picture.")
            val space = when (info.components) { 1 -> "/DeviceGray"; 3 -> "/DeviceRGB"; else -> fail("Page ${i + 1} uses an unsupported colour format.") }
            val (x, y, pw, ph) = place(info.width, info.height, p.pageW, p.pageH, p.marginPt).toList()
            val content = "q ${n(pw)} 0 0 ${n(ph)} ${n(x)} ${n(y)} cm /Im0 Do Q"
            obj(4 + 3 * i) { w("<< /Type /Page /Parent 2 0 R /MediaBox [0 0 ${n(p.pageW)} ${n(p.pageH)}] /Resources << /XObject << /Im0 ${5 + 3 * i} 0 R >> >> /Contents ${6 + 3 * i} 0 R >>") }
            obj(5 + 3 * i) {
                w("<< /Type /XObject /Subtype /Image /Width ${info.width} /Height ${info.height} /ColorSpace $space /BitsPerComponent 8 /Filter /DCTDecode /Length ${p.jpeg.size} >>\nstream\n")
                out.write(p.jpeg); w("\nendstream")
            }
            obj(6 + 3 * i) { w("<< /Length ${content.length} >>\nstream\n$content\nendstream") }
        }
        val xref = out.size(); val size = offsets.size + 1
        w("xref\n0 $size\n0000000000 65535 f \n")
        offsets.forEach { w(String.format(Locale.US, "%010d 00000 n \n", it)) }
        w("trailer\n<< /Size $size /Root 1 0 R /Info 3 0 R >>\nstartxref\n$xref\n%%EOF\n")
        return out.toByteArray()
    }

    /** "Scan 2026-12-20 1430.pdf" from a creation time "20261220143005" and an optional typed name. */
    fun fileName(typed: String, created: String): String {
        val clean = typed.replace(Regex("""[\\/:*?"<>|\u0000-\u001F]"""), " ").replace(Regex("""\s+"""), " ").trim().removeSuffix(".pdf").trim().take(80)
        val stamp = "${created.substring(0, 4)}-${created.substring(4, 6)}-${created.substring(6, 8)} ${created.substring(8, 12)}"
        return (if (clean.isEmpty()) "Scan $stamp" else clean) + ".pdf"
    }
}

/**
 * Dots per inch of a saved page [pxW] × [pxH] printed on [paper] (turned to match the picture), limited by the
 * tighter of its two sides.
 */
fun pageDpi(pxW: Int, pxH: Int, paper: Paper): Double {
    val short = min(paper.wMm, paper.hMm) / 25.4; val long = max(paper.wMm, paper.hMm) / 25.4
    return min(min(pxW, pxH) / short, max(pxW, pxH) / long)
}

/** Dots per inch a picture of [pixels] spread over the paper gives. */
fun dpiFor(pixels: Double, paper: Paper): Double = sqrt(pixels / (paper.wMm / 25.4 * (paper.hMm / 25.4)))

fun buildSpec() = AppSpec(
    title = "Document Scanner",
    tagline = "Scan pages to PDF",
    fields = listOf(
        Field("paper", "Paper size (also the PDF's page size)", FieldType.SELECT, Paper.A4.label, Paper.values().map { it.label }),
        Field("mode", "Scanned pages are saved in", FieldType.SELECT, MODE_COLOUR, listOf(MODE_COLOUR, MODE_GREY, MODE_BW)),
        Field("margin", "White margin around each page in the PDF (mm)", default = "0"),
        Field("title", "PDF name (blank: Scan + date and time)", FieldType.TEXT, ""),
        Field("dpi", "Sharpness you need (dpi)", default = "200", help = "150 is enough to read on screen, 200 to print text, 300 for small print."),
        Field("camera", "Camera picture size (megapixels)", default = "12", help = "\"Use this phone's camera\" above fills this in."),
        Field("fill", "How much of the photo the page fills (%)", default = "70", help = "Share of the photo's area covered by the page; about 70% when it nearly fills the picture."),
    ),
) { v ->
    val paper = Paper.of(v["paper"])
    val mode = v["mode"]?.takeIf { it in listOf(MODE_COLOUR, MODE_GREY, MODE_BW) } ?: fail("Choose how pages are saved.")
    val margin = Num.parse(v["margin"], "the margin", min = 0.0, max = 25.0)
    if (2 * margin >= min(paper.wMm, paper.hMm)) fail("A margin of ${Num.fmtSmart(margin)} mm leaves no room for the picture on this paper. Use a smaller margin.")
    val title = v["title"].orEmpty().trim()
    if (title.length > 80) fail("Keep the PDF name to 80 characters or fewer.")
    val dpi = Num.parse(v["dpi"], "the sharpness", min = 72.0, max = 600.0)
    val mp = Num.parse(v["camera"], "the camera's megapixels", min = 0.3, max = 200.0)
    val fill = Num.parse(v["fill"], "how much of the photo the page fills", min = 10.0, max = 100.0)
    val wIn = paper.wMm / 25.4; val hIn = paper.hMm / 25.4
    val needW = ceil(wIn * dpi - 1e-9).toLong(); val needH = ceil(hIn * dpi - 1e-9).toLong()
    val needMp = needW * needH / 1e6
    val cameraDpi = dpiFor(mp * 1e6 * fill / 100, paper)
    val appDpi = MAX_PAGE_SIDE / max(wIn, hIn)
    val saved = min(cameraDpi, appDpi)
    val verdict = when {
        saved + 0.5 >= dpi -> "Yes: pages come out at about ${Num.fmt(saved, 0)} dpi"
        cameraDpi + 0.5 < dpi -> "No: hold the phone closer so the page fills more of the photo, or use a lower dpi"
        else -> "No: this app saves up to ${Num.fmt(appDpi, 0)} dpi on this paper; use a flatbed scanner for ${Num.fmt(dpi, 0)} dpi"
    }
    val pageW = paper.wMm / 25.4 * 72; val pageH = paper.hMm / 25.4 * 72
    Output(
        items = listOf(
            "Sharp enough for ${Num.fmt(dpi, 0)} dpi?" to verdict,
            "Sharpness your camera gives" to "${Num.fmt(cameraDpi, 0)} dpi",
            "Pixels needed for ${Num.fmt(dpi, 0)} dpi" to "${Num.fmt(needW.toDouble(), 0)} × ${Num.fmt(needH.toDouble(), 0)} (${Num.fmt(needMp, 1)} MP)",
            "Camera needed when the page fills ${Num.fmtSmart(fill)}%" to "${Num.fmt(needMp / (fill / 100), 1)} MP",
            "Most this app saves on this paper" to "${Num.fmt(appDpi, 0)} dpi (pages up to ${Num.fmt(MAX_PAGE_SIDE.toDouble(), 0)} px long)",
            "PDF page" to "${Num.fmtSmart(paper.wMm)} × ${Num.fmtSmart(paper.hMm)} mm (${Num.fmt(pageW, 1)} × ${Num.fmt(pageH, 1)} pt), picture area ${Num.fmtSmart(Num.round(paper.wMm - 2 * margin, 1))} × ${Num.fmtSmart(Num.round(paper.hMm - 2 * margin, 1))} mm",
            "PDF file name" to if (title.isEmpty()) "Scan + date and time, like Scan 2026-12-20 1430.pdf" else PdfWriter.fileName(title, "20000101000000"),
        ),
        note = when (mode) {
            MODE_BW -> "Black and white suits typed or written text: shadows are evened out and files stay small. Photos on the page lose their shades."
            MODE_GREY -> "Greyscale keeps shades (stamps, photos, pencil) without colour."
            else -> "Colour keeps stamps, signatures in blue ink and photos as they are."
        } + " Sharpness here is dots per inch of paper: the camera's pixels that land on the page, spread over its size.",
    )
}
