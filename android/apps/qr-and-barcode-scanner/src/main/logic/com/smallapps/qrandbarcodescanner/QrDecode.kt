package com.smallapps.qrandbarcodescanner

import java.nio.ByteBuffer
import java.nio.charset.Charset
import java.nio.charset.CharacterCodingException
import java.nio.charset.CodingErrorAction

/**
 * QR Code decoding from a grid of modules (ISO/IEC 18004): format and version information,
 * unmasking, codeword order, de-interleaving, Reed-Solomon error correction and the data modes
 * (numeric, alphanumeric, byte, kanji, ECI). Pure Kotlin, tested on the JVM; [QrDetect] finds the
 * grid in a camera frame.
 */
class QrResult(val text: String, val version: Int, val level: Char, val corrected: Int)

/** A grid that is not a readable QR code; the scanner simply tries the next frame. */
class NotQr(message: String) : Exception(message)

object Gf {
    val exp = IntArray(512)
    val log = IntArray(256)

    init {
        var x = 1
        for (i in 0 until 255) {
            exp[i] = x; log[x] = i
            x = x shl 1
            if (x >= 256) x = x xor 0x11D
        }
        for (i in 255 until 512) exp[i] = exp[i - 255]
    }

    fun mul(a: Int, b: Int) = if (a == 0 || b == 0) 0 else exp[log[a] + log[b]]
    fun div(a: Int, b: Int): Int {
        require(b != 0)
        return if (a == 0) 0 else exp[(log[a] + 255 - log[b]) % 255]
    }
    fun inv(a: Int) = div(1, a)
}

object ReedSolomon {
    /**
     * Corrects [block] (data then [eccLen] error-correction bytes, first byte = highest power) in place.
     * Returns the number of bytes corrected; throws [NotQr] when there are more errors than it can fix.
     */
    fun correct(block: IntArray, eccLen: Int): Int {
        val n = block.size
        val synd = IntArray(eccLen) { j ->
            var s = 0
            val a = Gf.exp[j]
            for (c in block) s = Gf.mul(s, a) xor c
            s
        }
        if (synd.all { it == 0 }) return 0
        // Berlekamp-Massey: the error locator Lambda(x) = 1 + L1 x + ... (lowest power first).
        var c = intArrayOf(1)
        var b = intArrayOf(1)
        var l = 0
        var m = 1
        var bb = 1
        for (i in 0 until eccLen) {
            var d = synd[i]
            for (k in 1..l) if (k < c.size) d = d xor Gf.mul(c[k], synd[i - k])
            if (d == 0) { m++; continue }
            val coef = Gf.div(d, bb)
            val t = c.copyOf()
            val size = maxOf(c.size, b.size + m)
            val nc = c.copyOf(size)
            for (k in b.indices) nc[k + m] = nc[k + m] xor Gf.mul(coef, b[k])
            if (2 * l <= i) { l = i + 1 - l; b = t; bb = d; m = 1 } else m++
            c = nc
        }
        if (l == 0 || 2 * l > eccLen) throw NotQr("too many errors")
        // Chien search: Lambda(X^-1) = 0 marks an error at power p (index n-1-p).
        val positions = ArrayList<Int>()
        for (p in 0 until n) {
            val xinv = Gf.exp[(255 - p) % 255]
            if (eval(c, xinv) == 0) positions.add(p)
        }
        if (positions.size != l) throw NotQr("errors could not be located")
        // Omega(x) = S(x) Lambda(x) mod x^eccLen; Forney: e = X * Omega(X^-1) / Lambda'(X^-1).
        val omega = IntArray(eccLen)
        for (i in 0 until eccLen) for (k in c.indices) if (i - k >= 0) omega[i] = omega[i] xor Gf.mul(c[k], synd[i - k]) else break
        for (p in positions) {
            val x = Gf.exp[p]
            val xinv = Gf.exp[(255 - p) % 255]
            var deriv = 0
            var k = 1
            while (k < c.size) { deriv = deriv xor Gf.mul(c[k], pow(xinv, k - 1)); k += 2 }
            if (deriv == 0) throw NotQr("bad error locator")
            val e = Gf.mul(x, Gf.div(eval(omega, xinv), deriv))
            block[n - 1 - p] = block[n - 1 - p] xor e
        }
        // A real correction leaves no syndrome behind.
        for (j in 0 until eccLen) {
            var s = 0
            val a = Gf.exp[j]
            for (v in block) s = Gf.mul(s, a) xor v
            if (s != 0) throw NotQr("correction failed")
        }
        return l
    }

    private fun pow(a: Int, e: Int): Int = if (e == 0) 1 else if (a == 0) 0 else Gf.exp[(Gf.log[a] * e) % 255]

    /** Value of a polynomial given lowest power first. */
    private fun eval(poly: IntArray, x: Int): Int {
        var r = 0
        for (i in poly.indices.reversed()) r = Gf.mul(r, x) xor poly[i]
        return r
    }
}

object QrTables {
    // Error-correction bytes per block and number of blocks, ISO/IEC 18004 table 9, rows L, M, Q, H; index = version.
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
    /** Row of the tables for the 2-bit level in the format information (01 = L, 00 = M, 11 = Q, 10 = H). */
    fun row(levelBits: Int) = when (levelBits) { 1 -> 0; 0 -> 1; 3 -> 2; else -> 3 }
    fun eccPerBlock(levelBits: Int, ver: Int) = ECC_PER_BLOCK[row(levelBits)][ver]
    fun blocks(levelBits: Int, ver: Int) = BLOCKS[row(levelBits)][ver]
    fun levelName(levelBits: Int) = "MLHQ"[levelBits]

    fun rawDataModules(ver: Int): Int {
        var r = (16 * ver + 128) * ver + 64
        if (ver >= 2) {
            val n = ver / 7 + 2
            r -= (25 * n - 10) * n - 55
            if (ver >= 7) r -= 36
        }
        return r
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

    /** The 15 format bits for level bits and mask, BCH(15,5) protected and XORed with 0x5412. */
    fun formatWord(levelBits: Int, mask: Int): Int {
        val data = (levelBits shl 3) or mask
        var rem = data
        repeat(10) { rem = (rem shl 1) xor ((rem ushr 9) * 0x537) }
        return ((data shl 10) or rem) xor 0x5412
    }

    /** The 18 version bits (BCH(18,6)) of versions 7 to 40. */
    fun versionWord(ver: Int): Int {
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

    /** True where a module belongs to a finder, separator, timing, alignment, format or version pattern. */
    fun functionMap(ver: Int): Array<BooleanArray> {
        val s = ver * 4 + 17
        val f = Array(s) { BooleanArray(s) }
        fun box(x0: Int, y0: Int, w: Int, h: Int) { for (y in y0 until y0 + h) for (x in x0 until x0 + w) if (x in 0 until s && y in 0 until s) f[y][x] = true }
        box(0, 0, 9, 9); box(s - 8, 0, 8, 9); box(0, s - 8, 9, 8) // finders, separators and format areas
        box(6, 0, 1, s); box(0, 6, s, 1)
        val pos = alignmentPositions(ver)
        val n = pos.size
        for (i in 0 until n) for (j in 0 until n) {
            if ((i == 0 && j == 0) || (i == 0 && j == n - 1) || (i == n - 1 && j == 0)) continue
            box(pos[i] - 2, pos[j] - 2, 5, 5)
        }
        if (ver >= 7) { box(s - 11, 0, 3, 6); box(0, s - 11, 6, 3) }
        return f
    }
}

object QrDecoder {
    private fun hamming(a: Int, b: Int) = Integer.bitCount(a xor b)

    /** (level bits, mask) from the two copies of the format information, or null when neither is close to a valid word. */
    fun readFormat(m: Array<BooleanArray>): Pair<Int, Int>? {
        val s = m.size
        fun bit(x: Int, y: Int) = if (m[y][x]) 1 else 0
        var a = 0
        var b = 0
        for (i in 0..5) a = a or (bit(8, i) shl i)
        a = a or (bit(8, 7) shl 6) or (bit(8, 8) shl 7) or (bit(7, 8) shl 8)
        for (i in 9 until 15) a = a or (bit(14 - i, 8) shl i)
        for (i in 0 until 8) b = b or (bit(s - 1 - i, 8) shl i)
        for (i in 8 until 15) b = b or (bit(8, s - 15 + i) shl i)
        var best: Pair<Int, Int>? = null
        var bestD = 4
        for (lv in 0..3) for (mask in 0..7) {
            val w = QrTables.formatWord(lv, mask)
            val d = minOf(hamming(w, a), hamming(w, b))
            if (d < bestD) { bestD = d; best = lv to mask }
        }
        return best
    }

    /** The version from the version information (versions 7 and up), or null when unreadable. */
    fun readVersion(m: Array<BooleanArray>): Int? {
        val s = m.size
        var a = 0
        var b = 0
        for (i in 0 until 18) {
            val x = s - 11 + i % 3
            val y = i / 3
            if (m[y][x]) a = a or (1 shl i)
            if (m[x][y]) b = b or (1 shl i)
        }
        var best: Int? = null
        var bestD = 4
        for (v in 7..40) {
            val w = QrTables.versionWord(v)
            val d = minOf(hamming(w, a), hamming(w, b))
            if (d < bestD) { bestD = d; best = v }
        }
        return best
    }

    /** Decodes a square grid of modules (true = dark), size 21 to 177. */
    fun decode(m: Array<BooleanArray>): QrResult {
        val s = m.size
        if (s < 21 || s > 177 || (s - 17) % 4 != 0 || m.any { it.size != s }) throw NotQr("not a QR grid size")
        val ver = (s - 17) / 4
        if (ver >= 7) {
            val v = readVersion(m) ?: throw NotQr("version information unreadable")
            if (v != ver) throw NotQr("version information says $v")
        }
        val (lv, mask) = readFormat(m) ?: throw NotQr("format information unreadable")
        val fn = QrTables.functionMap(ver)
        val raw = QrTables.rawDataModules(ver) / 8
        val words = IntArray(raw)
        var i = 0
        var right = s - 1
        while (right >= 1) {
            if (right == 6) right = 5
            for (vert in 0 until s) for (j in 0..1) {
                val x = right - j
                val up = ((right + 1) and 2) == 0
                val y = if (up) s - 1 - vert else vert
                if (!fn[y][x] && i < raw * 8) {
                    val dark = m[y][x] != QrTables.maskAt(mask, x, y)
                    if (dark) words[i ushr 3] = words[i ushr 3] or (0x80 ushr (i and 7))
                    i++
                }
            }
            right -= 2
        }
        val nBlocks = QrTables.blocks(lv, ver)
        val eccLen = QrTables.eccPerBlock(lv, ver)
        val nShort = nBlocks - raw % nBlocks
        val shortLen = raw / nBlocks
        val blocks = Array(nBlocks) { IntArray(shortLen + 1) }
        var k = 0
        for (col in 0..shortLen) for (j in 0 until nBlocks) {
            if (col != shortLen - eccLen || j >= nShort) blocks[j][col] = words[k++]
        }
        var corrected = 0
        val data = ArrayList<Int>()
        for (j in 0 until nBlocks) {
            val block = if (j < nShort) blocks[j].copyOfRange(0, shortLen - eccLen) + blocks[j].copyOfRange(shortLen - eccLen + 1, shortLen + 1)
            else blocks[j]
            corrected += ReedSolomon.correct(block, eccLen)
            for (t in 0 until block.size - eccLen) data.add(block[t])
        }
        return QrResult(parseData(data.toIntArray(), ver), ver, QrTables.levelName(lv), corrected)
    }

    private const val ALNUM = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ \$%*+-./:"

    private class Bits(val bytes: IntArray) {
        var pos = 0
        val left get() = bytes.size * 8 - pos
        fun read(n: Int): Int {
            if (n > left) throw NotQr("data ends early")
            var v = 0
            repeat(n) { v = (v shl 1) or ((bytes[pos ushr 3] ushr (7 - (pos and 7))) and 1); pos++ }
            return v
        }
    }

    private fun strict(cs: Charset, b: ByteArray): String? = try {
        cs.newDecoder().onMalformedInput(CodingErrorAction.REPORT).onUnmappableCharacter(CodingErrorAction.REPORT)
            .decode(ByteBuffer.wrap(b)).toString()
    } catch (e: CharacterCodingException) { null }

    /** Byte-mode text: the ECI's character set when one was given, else UTF-8 when valid, else ISO-8859-1. */
    fun bytesToText(b: ByteArray, eci: Int?): String {
        val named = when (eci) {
            26 -> Charsets.UTF_8
            1, 3 -> Charsets.ISO_8859_1
            20 -> try { Charset.forName("Shift_JIS") } catch (e: Exception) { null }
            else -> null
        }
        if (named != null) return String(b, named)
        return strict(Charsets.UTF_8, b) ?: String(b, Charsets.ISO_8859_1)
    }

    /** Reads the data codewords: segments of numeric, alphanumeric, byte and kanji data until the terminator. */
    fun parseData(data: IntArray, ver: Int): String {
        val bits = Bits(data)
        val out = StringBuilder()
        val pending = java.io.ByteArrayOutputStream()
        var eci: Int? = null
        fun flush() { if (pending.size() > 0) { out.append(bytesToText(pending.toByteArray(), eci)); pending.reset() } }
        val big = if (ver <= 9) 0 else if (ver <= 26) 1 else 2
        while (bits.left >= 4) {
            when (val mode = bits.read(4)) {
                0 -> break
                1 -> { // numeric
                    flush()
                    var n = bits.read(intArrayOf(10, 12, 14)[big])
                    while (n >= 3) { val v = bits.read(10); if (v >= 1000) throw NotQr("bad digits"); out.append(String.format(java.util.Locale.US, "%03d", v)); n -= 3 }
                    if (n == 2) { val v = bits.read(7); if (v >= 100) throw NotQr("bad digits"); out.append(String.format(java.util.Locale.US, "%02d", v)) }
                    if (n == 1) { val v = bits.read(4); if (v >= 10) throw NotQr("bad digits"); out.append(v) }
                }
                2 -> { // alphanumeric
                    flush()
                    var n = bits.read(intArrayOf(9, 11, 13)[big])
                    while (n >= 2) {
                        val v = bits.read(11)
                        if (v >= 45 * 45) throw NotQr("bad characters")
                        out.append(ALNUM[v / 45]).append(ALNUM[v % 45]); n -= 2
                    }
                    if (n == 1) { val v = bits.read(6); if (v >= 45) throw NotQr("bad characters"); out.append(ALNUM[v]) }
                }
                4 -> { // byte
                    val n = bits.read(if (big == 0) 8 else 16)
                    repeat(n) { pending.write(bits.read(8)) }
                }
                8 -> { // kanji, 13 bits each, Shift JIS
                    flush()
                    val n = bits.read(intArrayOf(8, 10, 12)[big])
                    val b = ByteArray(n * 2)
                    for (t in 0 until n) {
                        val v = bits.read(13)
                        var c = (v / 0xC0 shl 8) or (v % 0xC0)
                        c += if (c < 0x1F00) 0x8140 else 0xC140
                        b[2 * t] = (c shr 8).toByte(); b[2 * t + 1] = c.toByte()
                    }
                    out.append(bytesToText(b, 20))
                }
                7 -> { // ECI designator: 1, 2 or 3 bytes
                    flush()
                    val first = bits.read(8)
                    eci = when {
                        first and 0x80 == 0 -> first
                        first and 0xC0 == 0x80 -> ((first and 0x3F) shl 8) or bits.read(8)
                        first and 0xE0 == 0xC0 -> ((first and 0x1F) shl 16) or bits.read(16)
                        else -> throw NotQr("bad ECI")
                    }
                }
                3 -> bits.read(16) // structured append header: this symbol's part is read as it is
                5 -> {} // FNC1 (GS1) first position
                9 -> bits.read(8) // FNC1 second position: application indicator
                else -> throw NotQr("unknown mode $mode")
            }
        }
        flush()
        return out.toString()
    }
}
