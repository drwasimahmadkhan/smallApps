package com.smallapps.qrandbarcodescanner

import kotlin.math.abs

/**
 * EAN-13, UPC-A and EAN-8 product barcodes read from one line of pixels across the bars.
 * Bar widths are matched to the standard digit patterns (GS1 General Specifications, section 5.2):
 * each digit is 7 modules in 4 runs; the first EAN-13 digit is carried by which left digits use the
 * G (even parity) set. A read counts only when the check digit is right.
 */
class BarcodeResult(val type: String, val digits: String)

object Barcode {
    // Run widths (space, bar, space, bar) of the L set; the R set has the same widths starting with a bar.
    private val L = arrayOf(
        intArrayOf(3, 2, 1, 1), intArrayOf(2, 2, 2, 1), intArrayOf(2, 1, 2, 2), intArrayOf(1, 4, 1, 1), intArrayOf(1, 1, 3, 2),
        intArrayOf(1, 2, 3, 1), intArrayOf(1, 1, 1, 4), intArrayOf(1, 3, 1, 2), intArrayOf(1, 2, 1, 3), intArrayOf(3, 1, 1, 2),
    )
    // The G set is the R set read backwards.
    private val G = Array(10) { L[it].reversedArray() }
    // Which of the 6 left digits use the G set, for first digits 0 to 9 (bit 5 = second digit of the code).
    private val PARITY = intArrayOf(0b000000, 0b001011, 0b001101, 0b001110, 0b010011, 0b011001, 0b011100, 0b010101, 0b010110, 0b011010)

    /** EAN/UPC check digit for the digits before it: weights 3 and 1 from the right. */
    fun checkDigit(body: String): Int {
        var sum = 0
        for ((i, c) in body.reversed().withIndex()) sum += (c - '0') * if (i % 2 == 0) 3 else 1
        return (10 - sum % 10) % 10
    }

    private fun digit(runs: IntArray, from: Int, sets: Array<Array<IntArray>>): Pair<Int, Int>? {
        val total = runs[from] + runs[from + 1] + runs[from + 2] + runs[from + 3]
        if (total < 7) return null
        var best = -1; var bestErr = Double.MAX_VALUE; var second = Double.MAX_VALUE
        for ((si, set) in sets.withIndex()) for (d in 0..9) {
            var err = 0.0
            for (k in 0..3) err += abs(runs[from + k] * 7.0 / total - set[d][k])
            if (err < bestErr) { second = bestErr; bestErr = err; best = si * 10 + d } else if (err < second) second = err
        }
        if (bestErr > 1.6) return null
        return (best % 10) to (best / 10)
    }

    private fun guardOk(runs: IntArray, from: Int, n: Int, module: Double): Boolean =
        (from until from + n).all { runs[it].toDouble() in (module * 0.4)..(module * 2.2) }

    /**
     * Decodes run lengths that start with the first bar of the start guard (runs alternate bar, space, ...).
     * Returns null when the runs are not a valid EAN-13 / UPC-A / EAN-8 with a correct check digit.
     */
    fun fromRuns(runs: IntArray, start: Int): BarcodeResult? {
        for (len in intArrayOf(59, 43)) {
            if (start + len > runs.size) continue
            val digitsPerHalf = if (len == 59) 6 else 4
            val width = (start until start + len).sumOf { runs[it] }
            val module = width / (if (len == 59) 95.0 else 67.0)
            if (!guardOk(runs, start, 3, module)) continue
            val mid = start + 3 + 4 * digitsPerHalf
            if (!guardOk(runs, mid, 5, module) || !guardOk(runs, mid + 5 + 4 * digitsPerHalf, 3, module)) continue
            val sb = StringBuilder()
            var parity = 0
            var ok = true
            for (i in 0 until digitsPerHalf) {
                val r = digit(runs, start + 3 + 4 * i, if (len == 59) arrayOf(L, G) else arrayOf(L))
                if (r == null) { ok = false; break }
                sb.append(r.first); parity = (parity shl 1) or r.second
            }
            if (!ok) continue
            for (i in 0 until digitsPerHalf) {
                val r = digit(runs, mid + 5 + 4 * i, arrayOf(L))
                if (r == null) { ok = false; break }
                sb.append(r.first)
            }
            if (!ok) continue
            val code = if (len == 59) {
                val first = PARITY.indexOf(parity)
                if (first < 0) continue
                "$first$sb"
            } else sb.toString()
            if (checkDigit(code.dropLast(1)) != code.last() - '0') continue
            return when {
                len == 43 -> BarcodeResult("EAN-8", code)
                code[0] == '0' -> BarcodeResult("UPC-A", code.drop(1))
                else -> BarcodeResult("EAN-13", code)
            }
        }
        return null
    }

    /**
     * The dark/light split of one line, from its histogram: the deepest valley between the two main peaks
     * (bars and paper), as in ZXing's global histogram method; null when the line has no clear contrast.
     */
    fun blackPoint(lum: IntArray): Int? {
        val buckets = IntArray(32)
        for (v in lum) buckets[(v.coerceIn(0, 255)) shr 3]++
        val first = buckets.indices.maxByOrNull { buckets[it] }!!
        var second = 0; var bestScore = -1L
        for (j in buckets.indices) {
            val score = buckets[j].toLong() * (j - first) * (j - first)
            if (score > bestScore) { bestScore = score; second = j }
        }
        val lo = minOf(first, second); val hi = maxOf(first, second)
        if (hi - lo <= 2) return null
        val top = buckets.max()
        var valley = hi - 1; var best = -1L
        for (x in hi - 1 downTo lo + 1) {
            val a = (x - lo).toLong()
            val score = a * a * (hi - x) * (top - buckets[x])
            if (score > best) { best = score; valley = x }
        }
        return valley shl 3
    }

    /** Reads one line of luminance values (0 = black, 255 = white), in either direction. */
    fun scanLine(lum: IntArray): BarcodeResult? {
        val n = lum.size
        if (n < 60) return null
        val t = blackPoint(lum) ?: return null
        // A light sharpening (4 x centre - neighbours) / 2 undoes some of the camera's blur at bar edges.
        val dark = BooleanArray(n) { i ->
            val l = lum[maxOf(0, i - 1)]; val r = lum[minOf(n - 1, i + 1)]
            (lum[i] * 4 - l - r) / 2 < t
        }
        for (reverse in booleanArrayOf(false, true)) {
            val seq = if (reverse) dark.reversedArray() else dark
            val runs = ArrayList<Int>(); val cols = ArrayList<Boolean>()
            var i = 0
            while (i < n) { var e = i; while (e < n && seq[e] == seq[i]) e++; runs.add(e - i); cols.add(seq[i]); i = e }
            val arr = runs.toIntArray()
            for (s in 1 until arr.size) {
                if (!cols[s]) continue
                // A quiet zone before the start guard: light, at least three times the first bar.
                if (arr[s - 1] < 3 * arr[s]) continue
                fromRuns(arr, s)?.let { return it }
            }
        }
        return null
    }

    /** Tries horizontal and vertical lines through the middle part of a luminance image. */
    fun scan(lum: ByteArray, width: Int, height: Int): BarcodeResult? {
        val lines = 7
        for (k in 0 until lines) {
            val y = height / 2 + (k - lines / 2) * height / 16
            if (y in 0 until height) scanLine(IntArray(width) { lum[y * width + it].toInt() and 0xFF })?.let { return it }
            val x = width / 2 + (k - lines / 2) * width / 16
            if (x in 0 until width) scanLine(IntArray(height) { lum[it * width + x].toInt() and 0xFF })?.let { return it }
        }
        return null
    }
}
