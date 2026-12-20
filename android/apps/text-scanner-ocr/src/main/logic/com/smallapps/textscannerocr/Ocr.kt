package com.smallapps.textscannerocr

import kotlin.math.abs
import kotlin.math.ceil
import kotlin.math.cos
import kotlin.math.floor
import kotlin.math.max
import kotlin.math.min
import kotlin.math.roundToInt
import kotlin.math.sin
import kotlin.math.sqrt

/*
 * A small optical character reader for clean printed English letters and digits, in plain Kotlin (no libraries).
 *
 *  1. Grey picture -> ink/paper with a local (Sauvola) threshold worked out on a coarse grid of blocks, so uneven
 *     light and shadows across a photo do not swallow the text. Light text on a dark background is turned round.
 *  2. Deskew: the angle (within +-15 degrees) at which the rows of ink line up best (the sharpest projection
 *     profile), then the grey picture is turned back by that angle and thresholded again.
 *  3. Connected ink blobs; specks and long rules are dropped. Text lines are the runs of rows covered by the
 *     middle halves of letter-sized blobs, and every blob goes to the nearest line.
 *  4. In a line, blobs that overlap from left to right (the dot of an i, the two dots of a colon, broken strokes)
 *     make one character. The line's baseline and capital height come from the characters themselves.
 *  5. Each character is drawn into a 32 x 32 grid (shape kept), and described by its ink in 8 x 8 zones, the
 *     direction of its edges in 4 x 4 zones and its size and place against the baseline. The nearest of the
 *     stored examples (Templates.kt, made from 8 printed typefaces at two sizes, sharp and slightly blurred) names it.
 *     Letters that touch are cut where the cut pieces read best. Small print is first doubled in size.
 *  6. Gaps wider than 0.28 of the capital height are spaces. Inside a word that is mostly digits a
 *     letter that is nearly as close to a digit becomes the digit (O -> 0, l -> 1), and the other way round.
 */

/** A grey picture: one byte per pixel, 0 black to 255 white, row by row. */
class GreyImage(val width: Int, val height: Int, val pixels: ByteArray) {
    init {
        require(width >= 0 && height >= 0 && pixels.size == width * height) { "pixels must hold width x height bytes" }
    }

    fun at(x: Int, y: Int) = pixels[y * width + x].toInt() and 255
}

/** What was read: the text, its line and character counts, the skew that was taken out and how many characters were a poor match. */
class OcrResult(val text: String, val lines: Int, val characters: Int, val skewDegrees: Double, val unsure: Int, val inverted: Boolean)

/** One character: its box in the deskewed picture and its own ink (only its blobs, not a neighbour's). */
class Glyph(val minX: Int, val minY: Int, val maxX: Int, val maxY: Int, val mask: BooleanArray) {
    val w get() = maxX - minX + 1
    val h get() = maxY - minY + 1
}

/** A guess for one character: the character and its distance to the nearest stored example (smaller is better). */
class Guess(val ch: Char, val dist: Float)

object Ocr {
    const val GRID = 32
    const val CTX = 4
    const val SHAPE = 64
    const val DIRS = 64
    const val DIM = CTX + SHAPE + DIRS

    /** The app scales photos down to at most this many pixels on the longer side before reading them. */
    const val MAX_SIDE = 2600

    // Weights of the three kinds of feature in the distance (tuned on rendered text, see LogicTest).
    private const val W_CTX = 8.0f
    private const val W_SHAPE = 1.0f
    private const val W_DIR = 1.0f

    /** A distance above this means the character looks like none of the stored examples. */
    const val UNSURE = 5.0f

    // ----- 1. grey and threshold -----

    /** ARGB pixels (as Android's Bitmap.getPixels gives them) to grey; see-through pixels count as white paper. */
    fun fromArgb(argb: IntArray, w: Int, h: Int): GreyImage {
        require(w >= 0 && h >= 0 && argb.size >= w * h) { "argb must hold width x height pixels" }
        val p = ByteArray(w * h)
        for (i in 0 until w * h) {
            val c = argb[i]
            val a = c ushr 24 and 255
            val r = c shr 16 and 255
            val g = c shr 8 and 255
            val b = c and 255
            val lum = (r * 299 + g * 587 + b * 114) / 1000
            p[i] = ((lum * a + 255 * (255 - a)) / 255).toByte()
        }
        return GreyImage(w, h, p)
    }

    /** Otsu's threshold: the grey level that best splits the picture's histogram into two groups (dark is 0..level). */
    fun otsu(img: GreyImage): Int {
        val hist = IntArray(256)
        for (b in img.pixels) hist[b.toInt() and 255]++
        val total = img.pixels.size.toDouble()
        if (total == 0.0) return 128
        var sumAll = 0.0
        for (i in 0..255) sumAll += i * hist[i].toDouble()
        var wB = 0.0
        var sumB = 0.0
        var best = -1.0
        var first = 128
        var last = 128
        for (t in 0..255) {
            wB += hist[t]
            sumB += t * hist[t].toDouble()
            if (wB == 0.0) continue
            val wF = total - wB
            if (wF == 0.0) break
            val mB = sumB / wB
            val mF = (sumAll - sumB) / wF
            val between = wB * wF * (mB - mF) * (mB - mF)
            if (between > best * (1 + 1e-12)) { best = between; first = t; last = t } else if (between >= best * (1 - 1e-12)) last = t
        }
        // With an empty gap between the two groups every level in the gap splits them equally well: take its middle.
        return (first + last) / 2
    }

    /**
     * Ink (true) or paper (false) for every pixel. Sauvola's local threshold T = m (1 + k (s / 128 - 1)), with the
     * mean m and spread s of a window about an eighth of the picture's shorter side, worked out per block and
     * blended between blocks. Where a window is flat (s < 10), only pixels darker than 3/4 of Otsu's level are
     * ink, so plain paper stays paper and the inside of very thick strokes stays ink.
     */
    fun binarize(img: GreyImage): BooleanArray {
        val w = img.width
        val h = img.height
        val px = img.pixels
        val ink = BooleanArray(w * h)
        if (w == 0 || h == 0) return ink
        val win = (min(w, h) / 8).coerceIn(24, 160)
        val b = max(4, win / 4)
        val bw = (w + b - 1) / b
        val bh = (h + b - 1) / b
        val w1 = bw + 1
        val i1 = DoubleArray(w1 * (bh + 1))
        val i2 = DoubleArray(w1 * (bh + 1))
        val iN = DoubleArray(w1 * (bh + 1))
        val s1 = DoubleArray(bw * bh)
        val s2 = DoubleArray(bw * bh)
        val n = IntArray(bw * bh)
        for (y in 0 until h) {
            val row = (y / b) * bw
            val base = y * w
            for (x in 0 until w) {
                val v = (px[base + x].toInt() and 255).toDouble()
                val k = row + x / b
                s1[k] += v; s2[k] += v * v; n[k]++
            }
        }
        for (by in 0 until bh) for (bx in 0 until bw) {
            val k = by * bw + bx
            val o = (by + 1) * w1 + bx + 1
            i1[o] = s1[k] + i1[o - 1] + i1[o - w1] - i1[o - w1 - 1]
            i2[o] = s2[k] + i2[o - 1] + i2[o - w1] - i2[o - w1 - 1]
            iN[o] = n[k] + iN[o - 1] + iN[o - w1] - iN[o - w1 - 1]
        }
        val r = max(1, (win / 2 + b / 2) / b)
        val dark = otsu(img) * 0.75
        val thr = FloatArray(bw * bh)
        for (by in 0 until bh) for (bx in 0 until bw) {
            val x0 = max(0, bx - r); val x1 = min(bw, bx + r + 1)
            val y0 = max(0, by - r); val y1 = min(bh, by + r + 1)
            fun rect(a: DoubleArray) = a[y1 * w1 + x1] - a[y0 * w1 + x1] - a[y1 * w1 + x0] + a[y0 * w1 + x0]
            val cnt = rect(iN)
            val m = rect(i1) / cnt
            val s = sqrt(max(0.0, rect(i2) / cnt - m * m))
            thr[by * bw + bx] = (if (s < 10) dark else m * (1 + K * (s / 128 - 1))).toFloat()
        }
        val half = b / 2.0
        for (y in 0 until h) {
            val fy = ((y - half) / b).coerceIn(0.0, (bh - 1).toDouble())
            val by0 = floor(fy).toInt()
            val by1 = min(bh - 1, by0 + 1)
            val ty = (fy - by0).toFloat()
            val base = y * w
            for (x in 0 until w) {
                val fx = ((x - half) / b).coerceIn(0.0, (bw - 1).toDouble())
                val bx0 = floor(fx).toInt()
                val bx1 = min(bw - 1, bx0 + 1)
                val tx = (fx - bx0).toFloat()
                val top = thr[by0 * bw + bx0] * (1 - tx) + thr[by0 * bw + bx1] * tx
                val bot = thr[by1 * bw + bx0] * (1 - tx) + thr[by1 * bw + bx1] * tx
                val t = top * (1 - ty) + bot * ty
                ink[base + x] = (px[base + x].toInt() and 255) < t
            }
        }
        return ink
    }

    /** Sauvola's k: higher keeps strokes thinner (fewer touching letters), lower keeps faint hairlines. */
    const val K = 0.34

    /** Letters smaller than this (median blob height in pixels) are read from a picture twice the size. */
    const val SMALL = 20

    /** The largest picture (in pixels) the reader makes when it doubles a picture of small print. */
    const val MAX_PIXELS = 8_000_000L

    /** The picture at twice the width and height, bilinear. */
    fun double(img: GreyImage): GreyImage {
        val w = img.width
        val h = img.height
        val nw = w * 2
        val out = ByteArray(nw * h * 2)
        for (y in 0 until h * 2) {
            val sy = ((y - 0.5) / 2).coerceIn(0.0, (h - 1).toDouble())
            val y0 = floor(sy).toInt()
            val y1 = min(h - 1, y0 + 1)
            val fy = sy - y0
            for (x in 0 until nw) {
                val sx = ((x - 0.5) / 2).coerceIn(0.0, (w - 1).toDouble())
                val x0 = floor(sx).toInt()
                val x1 = min(w - 1, x0 + 1)
                val fx = sx - x0
                val v = (img.at(x0, y0) * (1 - fx) + img.at(x1, y0) * fx) * (1 - fy) + (img.at(x0, y1) * (1 - fx) + img.at(x1, y1) * fx) * fy
                out[y * nw + x] = v.roundToInt().toByte()
            }
        }
        return GreyImage(nw, h * 2, out)
    }

    /** The picture turned clockwise by [quarters] quarter turns (for a photo taken sideways). */
    fun turn(img: GreyImage, quarters: Int): GreyImage {
        val q = ((quarters % 4) + 4) % 4
        if (q == 0) return img
        val w = img.width
        val h = img.height
        val nw = if (q == 2) w else h
        val nh = if (q == 2) h else w
        val out = ByteArray(w * h)
        for (y in 0 until nh) for (x in 0 until nw) {
            val sx: Int
            val sy: Int
            when (q) {
                1 -> { sx = y; sy = h - 1 - x }
                2 -> { sx = w - 1 - x; sy = h - 1 - y }
                else -> { sx = w - 1 - y; sy = x }
            }
            out[y * nw + x] = img.pixels[sy * w + sx]
        }
        return GreyImage(nw, nh, out)
    }

    /** The picture with dark and light swapped (for light text on a dark background). */
    fun invert(img: GreyImage) = GreyImage(img.width, img.height, ByteArray(img.pixels.size) { (255 - (img.pixels[it].toInt() and 255)).toByte() })

    // ----- 2. deskew -----

    /**
     * The slope of the text lines in degrees (positive when lines fall to the right, as y grows downwards),
     * between -[maxDeg] and +[maxDeg]: the angle whose projection of the ink onto the vertical is sharpest
     * (largest sum of squared row counts). 0 when there is too little ink to tell.
     */
    fun skewDegrees(ink: BooleanArray, w: Int, h: Int, maxDeg: Double = 15.0): Double {
        var count = 0
        for (v in ink) if (v) count++
        if (count < 50) return 0.0
        val step = max(1, count / 80_000)
        val xs = IntArray(count / step + 1)
        val ys = IntArray(count / step + 1)
        var n = 0
        var seen = 0
        for (y in 0 until h) for (x in 0 until w) if (ink[y * w + x]) {
            if (seen++ % step == 0 && n < xs.size) { xs[n] = x - w / 2; ys[n] = y - h / 2; n++ }
        }
        val off = w + h
        val bins = IntArray(2 * off + 2)
        fun score(deg: Double): Double {
            val t = Math.toRadians(deg)
            val s = sin(t)
            val c = cos(t)
            java.util.Arrays.fill(bins, 0)
            for (i in 0 until n) bins[(-xs[i] * s + ys[i] * c).roundToInt() + off]++
            var sum = 0.0
            for (v in bins) sum += v.toDouble() * v
            return sum
        }
        var best = 0.0
        var bestScore = score(0.0)
        val flat = bestScore
        var a = -maxDeg
        while (a <= maxDeg + 1e-9) {
            val sc = score(a)
            if (sc > bestScore * 1.0000001) { bestScore = sc; best = a }
            a += 0.5
        }
        val centre = best
        a = centre - 0.5
        while (a <= centre + 0.5 + 1e-9) {
            if (abs(a) <= maxDeg) {
                val sc = score(a)
                if (sc > bestScore * 1.0000001) { bestScore = sc; best = a }
            }
            a += 0.1
        }
        // Not clearly better than level: keep the picture as it is.
        if (bestScore < flat * 1.02) return 0.0
        return Math.round(best * 10) / 10.0
    }

    /**
     * The picture turned so that lines sloping at [deg] (as [skewDegrees] measures) become level; the canvas grows
     * to keep the corners, and new area takes the mean grey of the picture's border. Bilinear sampling.
     */
    fun rotate(img: GreyImage, deg: Double): GreyImage {
        if (abs(deg) < 0.05 || img.width == 0 || img.height == 0) return img
        val t = Math.toRadians(deg)
        val c = cos(t)
        val s = sin(t)
        val w = img.width
        val h = img.height
        val nw = ceil(w * abs(c) + h * abs(s)).toInt()
        val nh = ceil(w * abs(s) + h * abs(c)).toInt()
        val out = ByteArray(nw * nh)
        val cx = (w - 1) / 2.0
        val cy = (h - 1) / 2.0
        val ncx = (nw - 1) / 2.0
        val ncy = (nh - 1) / 2.0
        val src = img.pixels
        // New area takes the mean of the picture's border, so no false edge or streak appears against the paper.
        var ring = 0L
        var ringN = 0
        for (x in 0 until w) { ring += (src[x].toInt() and 255) + (src[(h - 1) * w + x].toInt() and 255); ringN += 2 }
        for (y in 0 until h) { ring += (src[y * w].toInt() and 255) + (src[y * w + w - 1].toInt() and 255); ringN += 2 }
        val fill = ring.toDouble() / ringN
        for (v in 0 until nh) {
            val dv = v - ncy
            for (u in 0 until nw) {
                val du = u - ncx
                val x = cx + du * c - dv * s
                val y = cy + du * s + dv * c
                val x0 = floor(x).toInt()
                val y0 = floor(y).toInt()
                val fx = x - x0
                val fy = y - y0
                fun p(xx: Int, yy: Int) = if (xx < 0 || yy < 0 || xx >= w || yy >= h) fill else (src[yy * w + xx].toInt() and 255).toDouble()
                val value = (p(x0, y0) * (1 - fx) + p(x0 + 1, y0) * fx) * (1 - fy) + (p(x0, y0 + 1) * (1 - fx) + p(x0 + 1, y0 + 1) * fx) * fy
                out[v * nw + u] = value.roundToInt().coerceIn(0, 255).toByte()
            }
        }
        return GreyImage(nw, nh, out)
    }

    // ----- 3. blobs and lines -----

    class Blob(val id: Int, var minX: Int, var minY: Int, var maxX: Int, var maxY: Int, var area: Int) {
        val w get() = maxX - minX + 1
        val h get() = maxY - minY + 1
    }

    /** 8-connected blobs of ink: a label per pixel (0 = paper, blob id + 1 otherwise) and the blobs. */
    fun label(ink: BooleanArray, w: Int, h: Int): Pair<IntArray, List<Blob>> {
        val lab = IntArray(w * h)
        val blobs = ArrayList<Blob>()
        var stack = IntArray(1024)
        for (start in 0 until w * h) {
            if (!ink[start] || lab[start] != 0) continue
            val id = blobs.size
            val blob = Blob(id, start % w, start / w, start % w, start / w, 0)
            blobs += blob
            var sp = 0
            stack[sp++] = start
            lab[start] = id + 1
            while (sp > 0) {
                val p = stack[--sp]
                val x = p % w
                val y = p / w
                blob.area++
                if (x < blob.minX) blob.minX = x
                if (x > blob.maxX) blob.maxX = x
                if (y < blob.minY) blob.minY = y
                if (y > blob.maxY) blob.maxY = y
                for (dy in -1..1) {
                    val yy = y + dy
                    if (yy < 0 || yy >= h) continue
                    for (dx in -1..1) {
                        val xx = x + dx
                        if (xx < 0 || xx >= w) continue
                        val q = yy * w + xx
                        if (ink[q] && lab[q] == 0) {
                            lab[q] = id + 1
                            if (sp == stack.size) stack = stack.copyOf(stack.size * 2)
                            stack[sp++] = q
                        }
                    }
                }
            }
        }
        return lab to blobs
    }

    private fun median(v: List<Int>): Int = if (v.isEmpty()) 0 else v.sorted()[v.size / 2]

    /** The text lines, top to bottom, each a list of blobs left to right. */
    fun lines(blobs: List<Blob>): List<List<Blob>> {
        val sized = blobs.filter { it.h >= 4 }.map { it.h }.sorted()
        if (sized.isEmpty()) return emptyList()
        // The usual height of a letter: three quarters of the blobs are no taller (dots, commas and specks are many).
        val mh = sized[sized.size * 3 / 4].coerceAtLeast(4)
        // Specks, frames, rules and big smudges are not text.
        val keep = blobs.filter {
            it.area >= max(3, (0.004 * mh * mh).toInt()) && it.h <= 6 * mh && it.w <= 30 * mh && !(it.w > 12 * mh && it.h < mh / 2)
        }
        val letters = keep.filter { it.h >= 0.45 * mh && it.h <= 3 * mh }
        if (letters.isEmpty()) return emptyList()
        val maxY = keep.maxOf { it.maxY } + 2
        val profile = IntArray(maxY + 1)
        for (b in letters) {
            val q = b.h / 4
            for (y in b.minY + q..b.maxY - q) profile[y]++
        }
        val cores = ArrayList<IntArray>()
        var y = 0
        while (y <= maxY) {
            if (profile[y] > 0) {
                val s = y
                while (y <= maxY && profile[y] > 0) y++
                cores += intArrayOf(s, y - 1)
            } else y++
        }
        // A band made only of short blobs (a row of commas under capitals) is not a line of its own.
        val tallest = IntArray(cores.size)
        for (b in letters) {
            val cy = (b.minY + b.maxY) / 2
            val i = cores.indexOfFirst { cy >= it[0] - b.h / 4 && cy <= it[1] + b.h / 4 }
            if (i >= 0) tallest[i] = max(tallest[i], b.h)
        }
        val real = cores.indices.filter { tallest[it] >= 0.6 * mh }.map { cores[it] }.ifEmpty { cores }
        val groups = List(real.size) { ArrayList<Blob>() }
        for (b in keep) {
            val cy = (b.minY + b.maxY) / 2.0
            var best = -1
            var bestD = Double.MAX_VALUE
            for ((i, c) in real.withIndex()) {
                val d = if (cy < c[0]) c[0] - cy else if (cy > c[1]) cy - c[1] else 0.0
                if (d < bestD) { bestD = d; best = i }
            }
            val core = real[best]
            if (bestD <= 1.5 * (core[1] - core[0] + 1) + 2) groups[best] += b
        }
        return groups.filter { g -> g.any { it.h >= 0.45 * mh } }.map { g -> g.sortedBy { it.minX } }
    }

    /** Blobs of one line put together into characters: blobs that overlap by half the narrower width are one character. */
    fun characters(line: List<Blob>): List<List<Blob>> {
        val out = ArrayList<MutableList<Blob>>()
        val boxes = ArrayList<IntArray>() // minX, maxX
        for (b in line) {
            var merged = false
            for (i in out.indices.reversed()) {
                val box = boxes[i]
                if (box[1] < b.minX - 2 * b.w - 50) break
                val ov = min(box[1], b.maxX) - max(box[0], b.minX) + 1
                if (ov >= 0.5 * min(box[1] - box[0] + 1, b.w)) {
                    out[i] += b
                    box[0] = min(box[0], b.minX); box[1] = max(box[1], b.maxX)
                    merged = true
                    break
                }
            }
            if (!merged) { out += mutableListOf(b); boxes += intArrayOf(b.minX, b.maxX) }
        }
        return out.sortedBy { c -> c.minOf { it.minX } }
    }

    /** The character's own ink, cut out of the label picture. */
    fun glyph(parts: List<Blob>, lab: IntArray, w: Int): Glyph {
        val x0 = parts.minOf { it.minX }
        val y0 = parts.minOf { it.minY }
        val x1 = parts.maxOf { it.maxX }
        val y1 = parts.maxOf { it.maxY }
        val ids = parts.map { it.id + 1 }.toIntArray()
        val gw = x1 - x0 + 1
        val mask = BooleanArray(gw * (y1 - y0 + 1))
        for (y in y0..y1) for (x in x0..x1) {
            val l = lab[y * w + x]
            if (l != 0 && l in ids) mask[(y - y0) * gw + (x - x0)] = true
        }
        return Glyph(x0, y0, x1, y1, mask)
    }

    // ----- 5. features -----

    /**
     * The four size-and-place numbers of a character, in capital heights [cap] measured from the [baseline] row:
     * how high its top is, how high its bottom is (below 0 for a descender), its width and its height.
     */
    fun context(g: Glyph, baseline: Int, cap: Double) = floatArrayOf(
        ((baseline - g.minY + 1) / cap).toFloat(),
        ((baseline - g.maxY) / cap).toFloat(),
        (g.w / cap).toFloat(),
        (g.h / cap).toFloat(),
    )

    /**
     * The character's shape: drawn (aspect kept, centred) into a 32 x 32 grid of ink cover from 0 to 1;
     * then the mean cover of 8 x 8 zones and, from a Sobel filter, how much edge runs in each of four directions
     * in 4 x 4 zones (scaled so the 64 direction numbers have a length of 2).
     */
    fun shape(mask: BooleanArray, w: Int, h: Int): FloatArray {
        val n = GRID
        val g = FloatArray(n * n)
        val side = max(w, h).toFloat()
        val sc = (n - 2) / side
        val ox = (n - w * sc) / 2f
        val oy = (n - h * sc) / 2f
        for (y in 0 until h) for (x in 0 until w) {
            if (!mask[y * w + x]) continue
            val x0 = ox + x * sc
            val x1 = x0 + sc
            val y0 = oy + y * sc
            val y1 = y0 + sc
            var cy = floor(y0).toInt()
            while (cy < y1 && cy < n) {
                val oyv = min(y1, cy + 1f) - max(y0, cy.toFloat())
                var cx = floor(x0).toInt()
                while (cx < x1 && cx < n) {
                    val oxv = min(x1, cx + 1f) - max(x0, cx.toFloat())
                    if (oxv > 0 && oyv > 0 && cx >= 0 && cy >= 0) g[cy * n + cx] += oxv * oyv
                    cx++
                }
                cy++
            }
        }
        for (i in g.indices) if (g[i] > 1f) g[i] = 1f
        val out = FloatArray(SHAPE + DIRS)
        for (zy in 0 until 8) for (zx in 0 until 8) {
            var s = 0f
            for (y in zy * 4 until zy * 4 + 4) for (x in zx * 4 until zx * 4 + 4) s += g[y * n + x]
            out[zy * 8 + zx] = s / 16f
        }
        // Light smoothing before the edge directions, so one pixel's step does not swing a zone.
        val sm = FloatArray(n * n)
        for (y in 0 until n) for (x in 0 until n) {
            var s = 0f
            var c = 0
            for (dy in -1..1) for (dx in -1..1) {
                val yy = y + dy
                val xx = x + dx
                if (yy in 0 until n && xx in 0 until n) { s += g[yy * n + xx]; c++ }
            }
            sm[y * n + x] = s / c
        }
        val dir = FloatArray(DIRS)
        for (y in 1 until n - 1) for (x in 1 until n - 1) {
            fun v(dx: Int, dy: Int) = sm[(y + dy) * n + x + dx]
            val gx = (v(1, -1) + 2 * v(1, 0) + v(1, 1)) - (v(-1, -1) + 2 * v(-1, 0) + v(-1, 1))
            val gy = (v(-1, 1) + 2 * v(0, 1) + v(1, 1)) - (v(-1, -1) + 2 * v(0, -1) + v(1, -1))
            val mag = sqrt(gx * gx + gy * gy)
            if (mag < 1e-3f) continue
            var ang = Math.atan2(gy.toDouble(), gx.toDouble())
            if (ang < 0) ang += Math.PI
            val pos = ang / (Math.PI / 4) // 0..4, four directions with wrap-around
            val b0 = floor(pos).toInt() % 4
            val f = (pos - floor(pos)).toFloat()
            val b1 = (b0 + 1) % 4
            val zone = (y / 8) * 4 + (x / 8)
            dir[zone * 4 + b0] += mag * (1 - f)
            dir[zone * 4 + b1] += mag * f
        }
        var len = 0f
        for (v in dir) len += v * v
        len = sqrt(len)
        if (len > 0) for (i in dir.indices) out[SHAPE + i] = 2f * dir[i] / len
        return out
    }

    /** All features of a character: four context numbers then 128 shape numbers. */
    fun features(g: Glyph, baseline: Int, cap: Double): FloatArray {
        val f = FloatArray(DIM)
        context(g, baseline, cap).copyInto(f, 0)
        shape(g.mask, g.w, g.h).copyInto(f, CTX)
        return f
    }

    // Context numbers are stored as 0..63 over the range -1..2, shape numbers over 0..1 (direction over 0..2).
    fun quantize(f: FloatArray): IntArray = IntArray(DIM) { i ->
        val v = f[i]
        val q = when {
            i < CTX -> (v + 1f) / 3f
            i < CTX + SHAPE -> v
            else -> v / 2f
        }
        (q * 63f).roundToInt().coerceIn(0, 63)
    }

    fun dequantize(q: IntArray): FloatArray = FloatArray(DIM) { i ->
        val v = q[i] / 63f
        when {
            i < CTX -> v * 3f - 1f
            i < CTX + SHAPE -> v
            else -> v * 2f
        }
    }

    const val ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz+/"

    /** One stored example as text: its character then its 132 features, one ALPHABET letter each. */
    fun encode(ch: Char, f: FloatArray): String = ch + quantize(f).joinToString("") { ALPHABET[it].toString() }

    // ----- the stored examples -----

    private class Bank(val chars: CharArray, val cls: IntArray, val classes: CharArray, val feats: FloatArray)

    private val bank: Bank by lazy {
        val chars = ArrayList<Char>()
        val all = ArrayList<FloatArray>()
        for (chunk in Templates.DATA) for (rec in chunk.split(' ')) {
            if (rec.length != DIM + 1) continue
            chars += rec[0]
            all += dequantize(IntArray(DIM) { ALPHABET.indexOf(rec[it + 1]) })
        }
        val flat = FloatArray(all.size * DIM)
        all.forEachIndexed { i, f -> f.copyInto(flat, i * DIM) }
        val classes = chars.distinct().toCharArray()
        Bank(chars.toCharArray(), IntArray(chars.size) { classes.indexOf(chars[it]) }, classes, flat)
    }

    /** How many stored examples there are. */
    val examples: Int get() = bank.chars.size

    /** The characters the reader knows. */
    val known: Set<Char> get() = bank.classes.toSet()

    /** Weighted squared distance between two feature lists; stops early (returning more than [bound]) once past [bound]. */
    fun distance(a: FloatArray, b: FloatArray, bOff: Int = 0, bound: Float = Float.MAX_VALUE): Float {
        var sum = 0f
        for (i in 0 until CTX) { val e = a[i] - b[bOff + i]; sum += W_CTX * e * e }
        var i = CTX
        while (i < DIM) {
            if (sum > bound) return sum
            val wgt = if (i < CTX + SHAPE) W_SHAPE else W_DIR
            var part = 0f
            for (k in i until i + 16) { val e = a[k] - b[bOff + k]; part += e * e }
            sum += wgt * part
            i += 16
        }
        return sum
    }

    fun classify(f: FloatArray, top: Int = 6): List<Guess> {
        val bk = bank
        val best = FloatArray(bk.classes.size) { Float.MAX_VALUE }
        // Only guesses within 1.5 times the best (plus a little) are ever used, so further ones are cut short.
        var cut = Float.MAX_VALUE
        for (i in bk.chars.indices) {
            val c = bk.cls[i]
            val d = distance(f, bk.feats, i * DIM, min(best[c], cut))
            if (d < best[c] && d <= cut) {
                best[c] = d
                if (d * 1.5f + 0.2f < cut) cut = d * 1.5f + 0.2f
            }
        }
        return best.indices.filter { best[it] < Float.MAX_VALUE }.sortedBy { best[it] }.take(top).map { Guess(bk.classes[it], best[it]) }
    }

    // ----- 4 to 6. reading a whole picture -----

    class Placed(val glyph: Glyph, val guesses: List<Guess>, var ch: Char, val top: Float)

    /** Reads the picture; never throws for an odd picture (blank, tiny, all black), it just finds no text. */
    fun read(input: GreyImage): OcrResult {
        if (input.width < 8 || input.height < 8) return OcrResult("", 0, 0, 0.0, 0, false)
        var img = input
        var ink = binarize(img)
        var inverted = false
        var inkCount = 0
        for (v in ink) if (v) inkCount++
        if (inkCount > ink.size / 2) {
            img = invert(img); ink = binarize(img); inverted = true
        }
        val skew = skewDegrees(ink, img.width, img.height)
        if (abs(skew) >= 0.3) {
            img = rotate(img, skew)
            ink = binarize(img)
        }
        var labelled = label(ink, img.width, img.height)
        // Small print reads better at twice the size: the threshold then follows the strokes more closely.
        val small = labelled.second.filter { it.h >= 4 }.map { it.h }
        if (small.isNotEmpty() && median(small) < SMALL && img.width.toLong() * img.height * 4 <= MAX_PIXELS) {
            img = double(img)
            ink = binarize(img)
            labelled = label(ink, img.width, img.height)
        }
        val w = img.width
        val (lab, blobs) = labelled
        val lines = lines(blobs)

        // Baseline and capital height of each line.
        class LineInfo(val chars: List<Glyph>, val baseline: Int, var cap: Double)
        val infos = ArrayList<LineInfo>()
        for (line in lines) {
            val glyphs = characters(line).map { glyph(it, lab, w) }
            if (glyphs.isEmpty()) continue
            val maxH = glyphs.maxOf { it.h }
            val bodies = glyphs.filter { it.h >= 0.45 * maxH }
            val base = median(bodies.map { it.maxY })
            val above = bodies.map { base - it.minY + 1 }
            val amax = above.maxOrNull() ?: maxH
            val tall = above.filter { it >= 0.85 * amax }
            infos += LineInfo(glyphs, base, median(tall).toDouble().coerceAtLeast(3.0))
        }
        if (infos.isEmpty()) return OcrResult("", 0, 0, skew, 0, inverted)
        // A line of only small letters (no capitals, digits or tall letters) borrows the usual capital height.
        val usual = infos.map { it.cap }.sorted()[infos.size / 2]
        for (li in infos) if (li.cap < 0.8 * usual) li.cap = usual

        val out = StringBuilder()
        var count = 0
        var unsure = 0
        for ((n, li) in infos.withIndex()) {
            val placed = li.chars.flatMap { readGlyph(it, li.baseline, li.cap) }
            // Words: gaps wider than 0.28 of the capital height.
            val words = ArrayList<MutableList<Placed>>()
            var prev: Placed? = null
            for (p in placed) {
                if (prev == null || p.glyph.minX - prev.glyph.maxX - 1 > SPACE * li.cap) words += mutableListOf(p) else words.last() += p
                prev = p
            }
            val lineText = words.joinToString(" ") { word -> fixWord(word); word.joinToString("") { it.ch.toString() } }
            if (n > 0) out.append('\n')
            out.append(lineText.replace("''", "\""))
            count += placed.size
            unsure += placed.count { it.guesses.isEmpty() || it.guesses[0].dist > UNSURE }
        }
        return OcrResult(out.toString(), infos.size, count, skew, unsure, inverted)
    }

    private fun place(g: Glyph, baseline: Int, cap: Double): Placed {
        val f = features(g, baseline, cap)
        val gs = classify(f)
        return Placed(g, gs, gs.firstOrNull()?.ch ?: '?', f[0])
    }

    /** Columns [a, b) of a character, trimmed to their ink; null when they hold none. */
    fun columns(g: Glyph, a: Int, b: Int): Glyph? {
        var x0 = b
        var x1 = a - 1
        var y0 = g.h
        var y1 = -1
        for (y in 0 until g.h) for (x in a until b) if (g.mask[y * g.w + x]) {
            if (x < x0) x0 = x
            if (x > x1) x1 = x
            if (y < y0) y0 = y
            if (y > y1) y1 = y
        }
        if (y1 < 0) return null
        val nw = x1 - x0 + 1
        val nh = y1 - y0 + 1
        val mask = BooleanArray(nw * nh) { i -> g.mask[(y0 + i / nw) * g.w + x0 + i % nw] }
        return Glyph(g.minX + x0, g.minY + y0, g.minX + x1, g.minY + y1, mask)
    }

    /** Above this distance, or wider than this many capital heights, a character may be two or three touching ones. */
    const val TRY_SPLIT = 1.5f
    const val WIDE = 1.15

    /** What it costs to read one more character in a split, so a good single match is not cut up. */
    const val SPLIT_PENALTY = 0.35f

    /**
     * Reads one character, or several when letters touch (blur, tight spacing): cuts are tried at the thinnest
     * columns, and the cheapest way to read the pieces (sum of distances plus a penalty for each piece) wins.
     */
    fun readGlyph(g: Glyph, baseline: Int, cap: Double): List<Placed> {
        val whole = place(g, baseline, cap)
        val d0 = whole.guesses.firstOrNull()?.dist ?: Float.MAX_VALUE
        if (g.w < 0.5 * cap || (d0 < TRY_SPLIT && g.w < WIDE * cap)) return listOf(whole)
        val col = IntArray(g.w)
        for (y in 0 until g.h) for (x in 0 until g.w) if (g.mask[y * g.w + x]) col[x]++
        val minPart = max(2, (0.12 * cap).toInt())
        val range = minPart..g.w - minPart
        // Cut where few pixels are inked, and where the top edge dips or the bottom edge rises (two round letters touching).
        val top = IntArray(g.w) { g.h }
        val bottom = IntArray(g.w) { -1 }
        for (y in 0 until g.h) for (x in 0 until g.w) if (g.mask[y * g.w + x]) { if (y < top[x]) top[x] = y; if (y > bottom[x]) bottom[x] = y }
        val thin = range.filter { x -> col[x] <= col[x - 1] && (x + 1 >= g.w || col[x] <= col[x + 1]) }.sortedBy { col[it] }.take(5)
        val dip = (0.08 * cap).coerceAtLeast(1.5)
        val valleys = range.filter { x ->
            val l = (x - minPart until x).minOf { top[it] }
            val r = (x + 1..min(g.w - 1, x + minPart)).minOfOrNull { top[it] } ?: top[x]
            val bl = (x - minPart until x).maxOf { bottom[it] }
            val br = (x + 1..min(g.w - 1, x + minPart)).maxOfOrNull { bottom[it] } ?: bottom[x]
            (top[x] - max(l, r) >= dip && top[x] >= top[x - 1] && (x + 1 >= g.w || top[x] >= top[x + 1])) ||
                (min(bl, br) - bottom[x] >= dip && bottom[x] <= bottom[x - 1] && (x + 1 >= g.w || bottom[x] <= bottom[x + 1]))
        }
        val cuts = ArrayList<Int>()
        for (x in thin + valleys) if (cuts.none { abs(it - x) <= 1 } && cuts.size < 8) cuts += x
        cuts.sort()
        if (cuts.isEmpty()) return listOf(whole)
        val pts = listOf(0) + cuts + listOf(g.w)
        val last = pts.size - 1
        val cost = FloatArray(pts.size) { Float.MAX_VALUE }
        val from = IntArray(pts.size) { -1 }
        val seg = arrayOfNulls<Placed>(pts.size)
        cost[0] = 0f
        for (j in 1..last) for (i in 0 until j) {
            if (cost[i] == Float.MAX_VALUE) continue
            val p = if (i == 0 && j == last) whole else {
                if (pts[j] - pts[i] > 1.6 * cap) continue
                columns(g, pts[i], pts[j])?.let { place(it, baseline, cap) } ?: continue
            }
            val c = cost[i] + (p.guesses.firstOrNull()?.dist ?: 99f) + SPLIT_PENALTY
            if (c < cost[j]) { cost[j] = c; from[j] = i; seg[j] = p }
        }
        if (from[last] < 0) return listOf(whole)
        val parts = ArrayList<Placed>()
        var j = last
        while (j > 0) { parts += seg[j]!!; j = from[j] }
        return parts.reversed()
    }

    /** A gap wider than this many capital heights is a space. */
    const val SPACE = 0.28

    private const val SWAP = 1.3f

    private fun isLetter(c: Char) = c in 'A'..'Z' || c in 'a'..'z'
    private fun isDigit(c: Char) = c in '0'..'9'

    /** Word-level clean-up: digits inside numbers, letters inside words, I or l, and capital or small by height. */
    private fun fixWord(word: List<Placed>) {
        val digits = word.count { isDigit(it.ch) }
        val letters = word.count { isLetter(it.ch) }
        for (p in word) {
            val best = p.guesses.firstOrNull() ?: continue
            val want: ((Char) -> Boolean)? = when {
                digits > letters && isLetter(p.ch) -> ::isDigit
                letters > digits && isDigit(p.ch) -> ::isLetter
                else -> null
            }
            if (want != null) p.guesses.firstOrNull { want(it.ch) && it.dist <= best.dist * SWAP + 0.05f }?.let { p.ch = it.ch }
        }
        // Capital or small for letters that differ only in size.
        for (p in word) {
            val lower = p.ch.lowercaseChar()
            if (lower in "cosuvwxz") p.ch = if (p.top > 0.89f) lower.uppercaseChar() else lower
        }
        // A plain upright bar: I or l, by the letters around it.
        for ((i, p) in word.withIndex()) {
            if (p.ch != 'l' && p.ch != 'I') continue
            val best = p.guesses.first().dist
            val other = if (p.ch == 'l') 'I' else 'l'
            if (p.guesses.none { it.ch == other && it.dist <= best * SWAP + 0.05f }) continue
            val rest = word.filterIndexed { j, q -> j != i && isLetter(q.ch) }
            val lowers = rest.count { it.ch.isLowerCase() }
            val uppers = rest.count { it.ch.isUpperCase() }
            p.ch = when {
                rest.isEmpty() -> 'I'
                uppers > 0 && lowers == 0 -> 'I'
                i == 0 && i + 1 < word.size && word[i + 1].ch.isLowerCase() -> if (word[i + 1].ch in "aeiouy") 'l' else 'I'
                else -> 'l'
            }
        }
    }
}
