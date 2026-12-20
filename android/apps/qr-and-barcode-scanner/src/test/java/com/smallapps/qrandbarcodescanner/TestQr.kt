package com.smallapps.qrandbarcodescanner

/**
 * Test helper: a copy of the qr-code-maker app's encoder (ISO/IEC 18004, byte mode, all versions and levels),
 * used to make codes for the decoder tests. Kept in the tests so this app does not depend on another app.
 * Pure Kotlin so it can be tested on the JVM; the screen only draws [QrCode.dark].
 * The block tables are the standard ones (ISO/IEC 18004 table 9), in the layout used by
 * Project Nayuki's reference QR generator.
 */
enum class TEcc(val formatBits: Int, val recovers: String) { L(1, "about 7%"), M(0, "about 15%"), Q(3, "about 25%"), H(2, "about 30%") }

class TQrCode(val version: Int, val ecc: TEcc, val mask: Int, val dark: Array<BooleanArray>) {
    val size get() = dark.size
}

object TestQr {
    private val ECC_PER_BLOCK = arrayOf(
        intArrayOf(-1, 7, 10, 15, 20, 26, 18, 20, 24, 30, 18, 20, 24, 26, 30, 22, 24, 28, 30, 28, 28, 28, 28, 30, 30, 26, 28, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30),
        intArrayOf(-1, 10, 16, 26, 18, 24, 16, 18, 22, 22, 26, 30, 22, 22, 24, 24, 28, 28, 26, 26, 26, 26, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28),
        intArrayOf(-1, 13, 22, 18, 26, 18, 24, 18, 22, 20, 24, 28, 26, 24, 20, 30, 24, 28, 28, 26, 30, 28, 30, 30, 30, 30, 28, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30),
        intArrayOf(-1, 17, 28, 22, 16, 22, 28, 26, 26, 24, 28, 24, 28, 22, 24, 24, 30, 28, 28, 26, 28, 30, 24, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30),
    )
    private val BLOCKS = arrayOf(
        intArrayOf(-1, 1, 1, 1, 1, 1, 2, 2, 2, 2, 4, 4, 4, 4, 4, 6, 6, 6, 6, 7, 8, 8, 9, 9, 10, 12, 12, 12, 13, 14, 15, 16, 17, 18, 19, 19, 20, 21, 22, 24, 25),
        intArrayOf(-1, 1, 1, 1, 2, 2, 4, 4, 4, 5, 5, 5, 8, 9, 9, 10, 10, 11, 13, 14, 16, 17, 17, 18, 20, 21, 23, 25, 26, 28, 29, 31, 33, 35, 37, 38, 40, 43, 45, 47, 49),
        intArrayOf(-1, 1, 1, 2, 2, 4, 4, 6, 6, 8, 8, 8, 10, 12, 16, 12, 17, 16, 18, 21, 20, 23, 23, 25, 27, 29, 34, 34, 35, 38, 40, 43, 45, 48, 51, 53, 56, 59, 62, 65, 68),
        intArrayOf(-1, 1, 1, 2, 4, 4, 4, 5, 6, 8, 8, 11, 11, 16, 16, 18, 16, 19, 21, 25, 25, 25, 34, 30, 32, 35, 37, 40, 42, 45, 48, 51, 54, 57, 60, 63, 66, 70, 74, 77, 81),
    )
    private fun row(e: TEcc) = when (e) { TEcc.L -> 0; TEcc.M -> 1; TEcc.Q -> 2; TEcc.H -> 3 }

    /** Modules left for data and error correction after the fixed patterns. */
    fun rawDataModules(ver: Int): Int {
        var r = (16 * ver + 128) * ver + 64
        if (ver >= 2) {
            val n = ver / 7 + 2
            r -= (25 * n - 10) * n - 55
            if (ver >= 7) r -= 36
        }
        return r
    }

    fun dataCodewords(ver: Int, e: TEcc) = rawDataModules(ver) / 8 - ECC_PER_BLOCK[row(e)][ver] * BLOCKS[row(e)][ver]

    private fun countBits(ver: Int) = if (ver <= 9) 8 else 16

    /** Most bytes a code of this version and level holds in byte mode. */
    fun maxBytes(ver: Int, e: TEcc) = (dataCodewords(ver, e) * 8 - 4 - countBits(ver)) / 8

    /** Smallest version that holds [n] bytes, or null when even version 40 is too small. */
    fun versionFor(n: Int, e: TEcc): Int? = (1..40).firstOrNull { maxBytes(it, e) >= n }

    /** Byte-mode data codewords with terminator and 0xEC/0x11 padding. */
    fun dataBytes(data: ByteArray, ver: Int, e: TEcc): IntArray {
        val cap = dataCodewords(ver, e) * 8
        val bits = ArrayList<Boolean>(cap)
        fun put(v: Int, n: Int) { for (i in n - 1 downTo 0) bits.add((v ushr i) and 1 == 1) }
        put(4, 4)
        put(data.size, countBits(ver))
        data.forEach { put(it.toInt() and 0xFF, 8) }
        require(bits.size <= cap) { "data too long for version $ver" }
        put(0, minOf(4, cap - bits.size))
        put(0, (8 - bits.size % 8) % 8)
        var pad = 0xEC
        while (bits.size < cap) { put(pad, 8); pad = pad xor 0xEC xor 0x11 }
        return IntArray(cap / 8) { i -> (0 until 8).fold(0) { acc, j -> (acc shl 1) or (if (bits[i * 8 + j]) 1 else 0) } }
    }

    /** Multiplication in GF(2^8) with the QR polynomial x^8 + x^4 + x^3 + x^2 + 1. */
    fun gfMul(x: Int, y: Int): Int {
        var z = 0
        for (i in 7 downTo 0) {
            z = (z shl 1) xor ((z ushr 7) * 0x11D)
            z = z xor (((y ushr i) and 1) * x)
        }
        return z
    }

    private fun divisor(degree: Int): IntArray {
        val r = IntArray(degree); r[degree - 1] = 1
        var root = 1
        repeat(degree) {
            for (j in 0 until degree) {
                r[j] = gfMul(r[j], root)
                if (j + 1 < degree) r[j] = r[j] xor r[j + 1]
            }
            root = gfMul(root, 2)
        }
        return r
    }

    /** Reed-Solomon error correction codewords for one block. */
    fun errorCorrection(data: IntArray, degree: Int): IntArray {
        val div = divisor(degree)
        val r = IntArray(degree)
        for (b in data) {
            val f = b xor r[0]
            for (i in 0 until degree - 1) r[i] = r[i + 1]
            r[degree - 1] = 0
            for (i in 0 until degree) r[i] = r[i] xor gfMul(div[i], f)
        }
        return r
    }

    /** Splits the data into blocks, adds error correction to each and interleaves them. */
    fun interleave(data: IntArray, ver: Int, e: TEcc): IntArray {
        val nBlocks = BLOCKS[row(e)][ver]
        val eccLen = ECC_PER_BLOCK[row(e)][ver]
        val raw = rawDataModules(ver) / 8
        val nShort = nBlocks - raw % nBlocks
        val shortLen = raw / nBlocks
        val blocks = ArrayList<IntArray>()
        var k = 0
        for (i in 0 until nBlocks) {
            val len = shortLen - eccLen + if (i < nShort) 0 else 1
            val dat = data.copyOfRange(k, k + len)
            k += len
            val ecc = errorCorrection(dat, eccLen)
            blocks.add((if (i < nShort) dat + 0 else dat) + ecc)
        }
        val out = ArrayList<Int>(raw)
        for (i in blocks[0].indices) for (j in blocks.indices) {
            if (i != shortLen - eccLen || j >= nShort) out.add(blocks[j][i])
        }
        return out.toIntArray()
    }

    fun alignmentPositions(ver: Int): IntArray {
        if (ver == 1) return IntArray(0)
        val n = ver / 7 + 2
        val step = (ver * 8 + n * 3 + 5) / (n * 4 - 4) * 2
        val r = IntArray(n); r[0] = 6
        var pos = ver * 4 + 17 - 7
        for (i in n - 1 downTo 1) { r[i] = pos; pos -= step }
        return r
    }

    /** The 15 format bits (level and mask, BCH-protected, XOR 0x5412), most significant first. */
    fun formatBits(e: TEcc, mask: Int): Int {
        val data = (e.formatBits shl 3) or mask
        var rem = data
        repeat(10) { rem = (rem shl 1) xor ((rem ushr 9) * 0x537) }
        return ((data shl 10) or rem) xor 0x5412
    }

    /** The 18 version bits for versions 7 and up. */
    fun versionBits(ver: Int): Int {
        var rem = ver
        repeat(12) { rem = (rem shl 1) xor ((rem ushr 11) * 0x1F25) }
        return (ver shl 12) or rem
    }

    fun maskAt(mask: Int, x: Int, y: Int): Boolean = when (mask) {
        0 -> (x + y) % 2 == 0
        1 -> y % 2 == 0
        2 -> x % 3 == 0
        3 -> (x + y) % 3 == 0
        4 -> (x / 3 + y / 2) % 2 == 0
        5 -> x * y % 2 + x * y % 3 == 0
        6 -> (x * y % 2 + x * y % 3) % 2 == 0
        else -> ((x + y) % 2 + x * y % 3) % 2 == 0
    }

    private class Grid(val ver: Int) {
        val size = ver * 4 + 17
        val dark = Array(size) { BooleanArray(size) }
        val fixed = Array(size) { BooleanArray(size) }
        fun set(x: Int, y: Int, d: Boolean) { dark[y][x] = d; fixed[y][x] = true }
    }

    private fun bit(v: Int, i: Int) = (v ushr i) and 1 == 1

    private fun drawFormat(g: Grid, e: TEcc, mask: Int) {
        val b = formatBits(e, mask)
        val s = g.size
        for (i in 0..5) g.set(8, i, bit(b, i))
        g.set(8, 7, bit(b, 6)); g.set(8, 8, bit(b, 7)); g.set(7, 8, bit(b, 8))
        for (i in 9 until 15) g.set(14 - i, 8, bit(b, i))
        for (i in 0 until 8) g.set(s - 1 - i, 8, bit(b, i))
        for (i in 8 until 15) g.set(8, s - 15 + i, bit(b, i))
        g.set(8, s - 8, true)
    }

    private fun drawFixed(g: Grid, e: TEcc) {
        val s = g.size
        for (i in 0 until s) { g.set(6, i, i % 2 == 0); g.set(i, 6, i % 2 == 0) }
        for ((cx, cy) in listOf(3 to 3, s - 4 to 3, 3 to s - 4)) {
            for (dy in -4..4) for (dx in -4..4) {
                val d = maxOf(Math.abs(dx), Math.abs(dy))
                val x = cx + dx; val y = cy + dy
                if (x in 0 until s && y in 0 until s) g.set(x, y, d != 2 && d != 4)
            }
        }
        val pos = alignmentPositions(g.ver)
        val n = pos.size
        for (i in 0 until n) for (j in 0 until n) {
            if ((i == 0 && j == 0) || (i == 0 && j == n - 1) || (i == n - 1 && j == 0)) continue
            for (dy in -2..2) for (dx in -2..2) g.set(pos[i] + dx, pos[j] + dy, maxOf(Math.abs(dx), Math.abs(dy)) != 1)
        }
        drawFormat(g, e, 0)
        if (g.ver >= 7) {
            val b = versionBits(g.ver)
            for (i in 0 until 18) {
                val a = s - 11 + i % 3; val c = i / 3
                g.set(a, c, bit(b, i)); g.set(c, a, bit(b, i))
            }
        }
    }

    private fun drawData(g: Grid, words: IntArray) {
        val s = g.size
        var i = 0
        var right = s - 1
        while (right >= 1) {
            if (right == 6) right = 5
            for (vert in 0 until s) for (j in 0..1) {
                val x = right - j
                val up = ((right + 1) and 2) == 0
                val y = if (up) s - 1 - vert else vert
                if (!g.fixed[y][x] && i < words.size * 8) {
                    g.dark[y][x] = bit(words[i ushr 3], 7 - (i and 7))
                    i++
                }
            }
            right -= 2
        }
    }

    private fun applyMask(g: Grid, mask: Int) {
        for (y in 0 until g.size) for (x in 0 until g.size) if (!g.fixed[y][x] && maskAt(mask, x, y)) g.dark[y][x] = !g.dark[y][x]
    }

    /** The four penalty rules of ISO/IEC 18004 section 8.8.2; the mask with the lowest score is used. */
    fun penalty(m: Array<BooleanArray>): Int {
        val s = m.size
        var p = 0
        fun line(get: (Int) -> Boolean) {
            var run = 1
            for (i in 1 until s) {
                if (get(i) == get(i - 1)) run++ else { if (run >= 5) p += run - 2; run = 1 }
            }
            if (run >= 5) p += run - 2
            val a = booleanArrayOf(true, false, true, true, true, false, true, false, false, false, false)
            val b = a.reversedArray()
            for (i in 0..s - 11) {
                if ((0 until 11).all { get(i + it) == a[it] }) p += 40
                if ((0 until 11).all { get(i + it) == b[it] }) p += 40
            }
        }
        for (y in 0 until s) line { m[y][it] }
        for (x in 0 until s) line { m[it][x] }
        for (y in 0 until s - 1) for (x in 0 until s - 1) {
            val c = m[y][x]
            if (c == m[y][x + 1] && c == m[y + 1][x] && c == m[y + 1][x + 1]) p += 3
        }
        val darkCount = m.sumOf { r -> r.count { it } }
        val total = s * s
        p += (Math.abs(darkCount * 20 - total * 10) + total - 1) / total * 10 - 10
        return p
    }

    /** Encodes [data] at level [e] in the smallest version that fits; [mask] -1 picks the best mask. */
    fun encode(data: ByteArray, e: TEcc, mask: Int = -1): TQrCode {
        val ver = versionFor(data.size, e) ?: throw IllegalArgumentException("too long")
        val words = interleave(dataBytes(data, ver, e), ver, e)
        fun build(m: Int): Grid {
            val g = Grid(ver)
            drawFixed(g, e)
            drawData(g, words)
            applyMask(g, m)
            drawFormat(g, e, m)
            return g
        }
        val chosen = if (mask in 0..7) mask else (0..7).minByOrNull { penalty(build(it).dark) }!!
        val g = build(chosen)
        return TQrCode(ver, e, chosen, g.dark)
    }

    /** A symbol of version [ver] from ready-made data codewords (for the published numeric and alphanumeric examples). */
    fun encodeWords(dataWords: IntArray, ver: Int, e: TEcc, mask: Int): TQrCode {
        val words = interleave(dataWords, ver, e)
        val g = Grid(ver)
        drawFixed(g, e)
        drawData(g, words)
        applyMask(g, mask)
        drawFormat(g, e, mask)
        return TQrCode(ver, e, mask, g.dark)
    }

    /** Fixed-pattern map of a version, for tests: true where no data may go. */
    fun fixedMap(ver: Int): Array<BooleanArray> = Grid(ver).also { drawFixed(it, TEcc.L) }.fixed
}
