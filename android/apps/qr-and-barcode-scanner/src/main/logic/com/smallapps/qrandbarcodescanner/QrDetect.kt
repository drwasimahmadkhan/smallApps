package com.smallapps.qrandbarcodescanner

import kotlin.math.abs
import kotlin.math.hypot
import kotlin.math.roundToInt
import kotlin.math.sqrt

/**
 * Finding a QR code in a camera frame (the luminance plane of the preview, one byte per pixel):
 * local-threshold binarisation, the three finder patterns (1:1:3:1:1 runs, cross-checked both ways),
 * module size along the code's own axes, the bottom-right alignment pattern for perspective, then
 * sampling the module grid through a homography and handing it to [QrDecoder].
 */
class BitImage(val width: Int, val height: Int, val dark: BooleanArray) {
    fun get(x: Int, y: Int) = dark[y * width + x]
    fun inside(x: Int, y: Int) = x in 0 until width && y in 0 until height
}

data class Pt(val x: Double, val y: Double) {
    fun dist(o: Pt) = hypot(x - o.x, y - o.y)
}

object Binarizer {
    private const val BLOCK = 8

    /**
     * Dark/light for each pixel of a [width] x [height] luminance image ([lum] holds unsigned bytes, row by row).
     * Each 8 x 8 block's threshold is the mean of the 5 x 5 blocks around it, so shadows and uneven light are
     * handled; a flat block (range 24 or less) counts as light unless its neighbours are darker.
     */
    fun binarize(lum: ByteArray, width: Int, height: Int): BitImage {
        require(width > 0 && height > 0 && lum.size >= width * height)
        val bw = (width + BLOCK - 1) / BLOCK
        val bh = (height + BLOCK - 1) / BLOCK
        val avg = IntArray(bw * bh)
        for (by in 0 until bh) for (bx in 0 until bw) {
            var mn = 255; var mx = 0; var sum = 0; var n = 0
            for (y in by * BLOCK until minOf(height, by * BLOCK + BLOCK)) for (x in bx * BLOCK until minOf(width, bx * BLOCK + BLOCK)) {
                val v = lum[y * width + x].toInt() and 0xFF
                sum += v; n++
                if (v < mn) mn = v
                if (v > mx) mx = v
            }
            var a = sum / n
            if (mx - mn <= 24) {
                a = mn / 2
                if (by > 0 && bx > 0) {
                    val near = (avg[(by - 1) * bw + bx] + 2 * avg[by * bw + bx - 1] + avg[(by - 1) * bw + bx - 1]) / 4
                    if (mn < near) a = near
                }
            }
            avg[by * bw + bx] = a
        }
        val dark = BooleanArray(width * height)
        for (by in 0 until bh) for (bx in 0 until bw) {
            var sum = 0; var n = 0
            for (yy in maxOf(0, by - 2)..minOf(bh - 1, by + 2)) for (xx in maxOf(0, bx - 2)..minOf(bw - 1, bx + 2)) { sum += avg[yy * bw + xx]; n++ }
            val t = sum / n
            for (y in by * BLOCK until minOf(height, by * BLOCK + BLOCK)) for (x in bx * BLOCK until minOf(width, bx * BLOCK + BLOCK)) {
                dark[y * width + x] = (lum[y * width + x].toInt() and 0xFF) <= t
            }
        }
        return BitImage(width, height, dark)
    }
}

/** A 2-D projective transform (homography) fitted to four point pairs. */
class Homography private constructor(private val h: DoubleArray) {
    fun map(u: Double, v: Double): Pt {
        val w = h[6] * u + h[7] * v + 1.0
        return Pt((h[0] * u + h[1] * v + h[2]) / w, (h[3] * u + h[4] * v + h[5]) / w)
    }

    companion object {
        /** The transform taking each of [from] to the matching point of [to], or null when the points are degenerate. */
        fun fit(from: List<Pt>, to: List<Pt>): Homography? {
            require(from.size == 4 && to.size == 4)
            val a = Array(8) { DoubleArray(9) }
            for (i in 0 until 4) {
                val (u, v) = from[i]; val (x, y) = to[i]
                a[2 * i] = doubleArrayOf(u, v, 1.0, 0.0, 0.0, 0.0, -u * x, -v * x, x)
                a[2 * i + 1] = doubleArrayOf(0.0, 0.0, 0.0, u, v, 1.0, -u * y, -v * y, y)
            }
            for (col in 0 until 8) {
                val p = (col until 8).maxByOrNull { abs(a[it][col]) }!!
                if (abs(a[p][col]) < 1e-12) return null
                val t = a[p]; a[p] = a[col]; a[col] = t
                for (r in 0 until 8) if (r != col) {
                    val f = a[r][col] / a[col][col]
                    if (f != 0.0) for (c in col until 9) a[r][c] -= f * a[col][c]
                }
            }
            return Homography(DoubleArray(8) { a[it][8] / a[it][it] })
        }
    }
}

class FinderCandidate(var x: Double, var y: Double, var module: Double, var count: Int = 1) {
    val pt get() = Pt(x, y)
}

object QrDetect {
    private fun ratioOk(s: IntArray, slack: Double = 0.6): Boolean {
        val total = s.sum()
        if (total < 7 || s.any { it == 0 }) return false
        val m = total / 7.0
        val v = m * slack
        return abs(m - s[0]) < v && abs(m - s[1]) < v && abs(3 * m - s[2]) < 3 * v && abs(m - s[3]) < v && abs(m - s[4]) < v
    }

    /** Runs along a line through (cx, cy) in direction (dx, dy): the centre along that line, and the 5 run lengths, or null. */
    private fun crossCheck(img: BitImage, cx: Int, cy: Int, dx: Int, dy: Int, maxCount: Int, origTotal: Int): Pair<Double, Int>? {
        val s = IntArray(5)
        var x = cx; var y = cy
        while (img.inside(x, y) && img.get(x, y)) { s[2]++; x -= dx; y -= dy }
        if (!img.inside(x, y)) return null
        while (img.inside(x, y) && !img.get(x, y) && s[1] <= maxCount) { s[1]++; x -= dx; y -= dy }
        if (!img.inside(x, y) || s[1] > maxCount) return null
        while (img.inside(x, y) && img.get(x, y) && s[0] <= maxCount) { s[0]++; x -= dx; y -= dy }
        if (s[0] > maxCount) return null
        x = cx + dx; y = cy + dy
        while (img.inside(x, y) && img.get(x, y)) { s[2]++; x += dx; y += dy }
        if (!img.inside(x, y)) return null
        while (img.inside(x, y) && !img.get(x, y) && s[3] <= maxCount) { s[3]++; x += dx; y += dy }
        if (!img.inside(x, y) || s[3] > maxCount) return null
        while (img.inside(x, y) && img.get(x, y) && s[4] <= maxCount) { s[4]++; x += dx; y += dy }
        if (s[4] > maxCount) return null
        val total = s.sum()
        if (5 * abs(total - origTotal) >= 2 * origTotal || !ratioOk(s)) return null
        val end = if (dx != 0) x else y
        val dir = if (dx != 0) dx else dy
        return (end - dir * (s[4] + s[3] + s[2] / 2.0)) to total
    }

    /** Finder pattern candidates, strongest (seen on most rows) first. */
    fun finders(img: BitImage): List<FinderCandidate> {
        val found = ArrayList<FinderCandidate>()
        val step = if (img.height > 800) 3 else if (img.height > 400) 2 else 1
        val s = IntArray(5)
        fun handle(y: Int, endX: Int) {
            val total = s.sum()
            val cx = endX - s[4] - s[3] - s[2] / 2.0
            val (cy, vt) = crossCheck(img, cx.toInt(), y, 0, 1, s[2] * 2, total) ?: return
            val (rx, ht) = crossCheck(img, cx.toInt(), cy.toInt(), 1, 0, s[2] * 2, total) ?: return
            val module = (vt + ht) / 14.0
            val near = found.firstOrNull { abs(it.y - cy) <= it.module * 2 && abs(it.x - rx) <= it.module * 2 && abs(module - it.module) <= maxOf(1.0, it.module * 0.4) }
            if (near != null) {
                val n = near.count
                near.x = (near.x * n + rx) / (n + 1); near.y = (near.y * n + cy) / (n + 1)
                near.module = (near.module * n + module) / (n + 1); near.count = n + 1
            } else found.add(FinderCandidate(rx, cy, module))
        }
        var y = 0
        while (y < img.height) {
            s.fill(0)
            var cur = 0
            for (x in 0 until img.width) {
                if (img.get(x, y)) {
                    if (cur and 1 == 1) cur++
                    s[cur]++
                } else if (cur and 1 == 0) {
                    if (cur == 4) {
                        if (ratioOk(s)) handle(y, x)
                        s[0] = s[2]; s[1] = s[3]; s[2] = s[4]; s[3] = 1; s[4] = 0; cur = 3
                    } else { cur++; s[cur]++ }
                } else s[cur]++
            }
            if (cur == 4 && ratioOk(s)) handle(y, img.width)
            y += step
        }
        return found.sortedByDescending { it.count }
    }

    /** Three finders that best form the corners of a square code, as top-left, top-right, bottom-left; best first. */
    fun triples(c: List<FinderCandidate>): List<Triple<Pt, Pt, Pt>> {
        val top = c.take(12)
        val scored = ArrayList<Pair<Double, Triple<Pt, Pt, Pt>>>()
        for (i in top.indices) for (j in i + 1 until top.size) for (k in j + 1 until top.size) {
            val f = listOf(top[i], top[j], top[k])
            val ms = f.map { it.module }
            if (ms.max() > 1.6 * ms.min()) continue
            val p = f.map { it.pt }
            val d01 = p[0].dist(p[1]); val d02 = p[0].dist(p[2]); val d12 = p[1].dist(p[2])
            // The corner opposite the longest side is the top-left finder.
            val (tl, a, b) = when (maxOf(d01, d02, d12)) { d12 -> Triple(p[0], p[1], p[2]); d02 -> Triple(p[1], p[0], p[2]); else -> Triple(p[2], p[0], p[1]) }
            val la = tl.dist(a); val lb = tl.dist(b); val hyp = a.dist(b)
            val mod = ms.average()
            if (minOf(la, lb) < 10 * mod) continue
            val score = abs(la - lb) / maxOf(la, lb) + abs(hyp - sqrt(la * la + lb * lb)) / hyp
            if (score > 0.3) continue
            val cross = (a.x - tl.x) * (b.y - tl.y) - (a.y - tl.y) * (b.x - tl.x)
            scored.add(score to if (cross > 0) Triple(tl, a, b) else Triple(tl, b, a))
        }
        return scored.sortedBy { it.first }.map { it.second }.take(3)
    }

    /** Length of the black-white-black run walking from [from] towards [to] (from the centre of a finder: 3.5 modules). */
    private fun runLength(img: BitImage, from: Pt, to: Pt): Double? {
        val d = from.dist(to)
        if (d < 1) return null
        val ux = (to.x - from.x) / d; val uy = (to.y - from.y) / d
        var state = 0
        var t = 0.0
        while (t < d) {
            val x = (from.x + ux * t).toInt(); val y = (from.y + uy * t).toInt()
            if (!img.inside(x, y)) return null
            val dark = img.get(x, y)
            if (state == 0 && !dark) state = 1
            else if (state == 1 && dark) state = 2
            else if (state == 2 && !dark) return t
            t += 0.5
        }
        return null
    }

    private fun moduleAlong(img: BitImage, a: Pt, b: Pt): Double? {
        val away = Pt(2 * a.x - b.x, 2 * a.y - b.y)
        val r1 = runLength(img, a, b) ?: return null
        val r2 = runLength(img, a, away) ?: return null
        return (r1 + r2) / 7.0
    }

    /** Centres of alignment patterns within [radius] pixels of [guess], nearest first. */
    fun findAlignment(img: BitImage, guess: Pt, module: Double, radius: Double): List<Pt> {
        val x0 = maxOf(0, (guess.x - radius).toInt()); val x1 = minOf(img.width - 1, (guess.x + radius).toInt())
        val y0 = maxOf(0, (guess.y - radius).toInt()); val y1 = minOf(img.height - 1, (guess.y + radius).toInt())
        if (x1 - x0 < 3 * module || y1 - y0 < 3 * module) return emptyList()
        fun near(n: Int) = n >= 0.5 * module && n <= 1.6 * module
        val found = ArrayList<Pt>()
        for (y in y0..y1) {
            // Runs of this row inside the window: start index and length, alternating colours.
            val starts = ArrayList<Int>(); val lens = ArrayList<Int>(); val cols = ArrayList<Boolean>()
            var x = x0
            while (x <= x1) {
                val c = img.get(x, y); var e = x
                while (e <= x1 && img.get(e, y) == c) e++
                starts.add(x); lens.add(e - x); cols.add(c); x = e
            }
            for (i in 1 until starts.size - 1) {
                if (!cols[i] || !near(lens[i]) || !near(lens[i - 1]) || !near(lens[i + 1])) continue
                if (i < 2 || i + 2 >= starts.size) continue // needs the black ring on both sides
                val cx = starts[i] + lens[i] / 2
                // Vertically: the same light-dark-light around the centre.
                var up = y; while (up > 0 && img.get(cx, up - 1)) up--
                var dn = y; while (dn < img.height - 1 && img.get(cx, dn + 1)) dn++
                val centre = dn - up + 1
                var wu = 0; var yy = up - 1; while (yy >= 0 && !img.get(cx, yy)) { wu++; yy-- }
                if (yy < 0) continue
                var wd = 0; yy = dn + 1; while (yy < img.height && !img.get(cx, yy)) { wd++; yy++ }
                if (yy >= img.height) continue
                if (!near(centre) || !near(wu) || !near(wd)) continue
                val p = Pt(cx + 0.5, (up + dn) / 2.0 + 0.5)
                if (found.none { it.dist(p) < module }) found.add(p)
            }
        }
        return found.sortedBy { it.dist(guess) }
    }

    private fun sample(img: BitImage, t: Homography, dim: Int): Array<BooleanArray>? {
        val g = Array(dim) { BooleanArray(dim) }
        for (r in 0 until dim) for (c in 0 until dim) {
            val p = t.map(c + 0.5, r + 0.5)
            var x = p.x.toInt(); var y = p.y.toInt()
            if (x < -2 || y < -2 || x > img.width + 1 || y > img.height + 1) return null
            x = x.coerceIn(0, img.width - 1); y = y.coerceIn(0, img.height - 1)
            g[r][c] = img.get(x, y)
        }
        return g
    }

    private fun transpose(g: Array<BooleanArray>) = Array(g.size) { r -> BooleanArray(g.size) { c -> g[c][r] } }

    private fun tryGrid(g: Array<BooleanArray>): QrResult? {
        for (grid in listOf(g, transpose(g))) { // the transpose reads a mirrored code
            try { return QrDecoder.decode(grid) } catch (e: NotQr) { }
        }
        return null
    }

    /** Decodes the code whose finder centres are [tl], [tr] and [bl], or null. */
    fun decodeAt(img: BitImage, tl: Pt, tr: Pt, bl: Pt): QrResult? {
        val mh = listOfNotNull(moduleAlong(img, tl, tr), moduleAlong(img, tr, tl))
        val mv = listOfNotNull(moduleAlong(img, tl, bl), moduleAlong(img, bl, tl))
        if (mh.isEmpty() || mv.isEmpty()) return null
        val est = ((tl.dist(tr) / mh.average() + tl.dist(bl) / mv.average()) / 2).roundToInt() + 7
        val dims = when (est and 3) { 1 -> listOf(est, est - 4, est + 4); 0 -> listOf(est + 1, est - 3); 2 -> listOf(est - 1, est + 3); else -> listOf(est - 2, est + 2) }
            .filter { it in 21..177 }
        val module = (mh.average() + mv.average()) / 2
        for (dim0 in dims) {
            var dim = dim0
            var next: Int? = dim
            var tries = 0
            while (next != null && tries < 2) {
                dim = next; next = null; tries++
                val n = dim - 7.0
                val src = listOf(Pt(3.5, 3.5), Pt(dim - 3.5, 3.5), Pt(3.5, dim - 3.5))
                val dst = listOf(tl, tr, bl)
                val guess = Pt(tl.x + (tr.x - tl.x + bl.x - tl.x) * (n - 3) / n, tl.y + (tr.y - tl.y + bl.y - tl.y) * (n - 3) / n)
                var aps: List<Pt> = emptyList()
                if (dim >= 25) for (r in intArrayOf(4, 8, 16)) { aps = findAlignment(img, guess, module, r * module); if (aps.isNotEmpty()) break }
                val corner = Pt(tr.x + bl.x - tl.x, tr.y + bl.y - tl.y)
                val transforms = ArrayList<Homography>()
                for (ap in aps.take(3)) Homography.fit(src + Pt(dim - 6.5, dim - 6.5), dst + ap)?.let { transforms.add(it) }
                Homography.fit(src + Pt(dim - 3.5, dim - 3.5), dst + corner)?.let { transforms.add(it) }
                for (t in transforms) {
                    val g = sample(img, t, dim) ?: continue
                    tryGrid(g)?.let { return it }
                    if (dim >= 45 && next == null) {
                        // Version 7 and up carry their version: sample again when the size estimate was off.
                        val v = QrDecoder.readVersion(g) ?: QrDecoder.readVersion(transpose(g))
                        if (v != null && 17 + 4 * v != dim) next = 17 + 4 * v
                    }
                }
            }
        }
        return null
    }

    /** Finds and decodes a QR code in a luminance image, or null when there is none it can read. */
    fun scan(lum: ByteArray, width: Int, height: Int): QrResult? {
        val img = Binarizer.binarize(lum, width, height)
        for ((tl, tr, bl) in triples(finders(img))) decodeAt(img, tl, tr, bl)?.let { return it }
        return null
    }
}
