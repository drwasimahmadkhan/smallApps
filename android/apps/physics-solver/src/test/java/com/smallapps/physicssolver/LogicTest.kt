package com.smallapps.physicssolver

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private fun f(t: String) = FORMULAS.first { it.title.startsWith(t) }
    @Test fun force() {
        // F = 12 kg x 2.5 m/s2 = 30 N
        val s = buildSpec(); val o = s.compute(s.defaults())
        assertEquals("F (force)" to "30 N", o.items[0]); assertEquals("30 N", o.items[2].second); assertEquals(listOf("F", "force", "30", "N"), o.rows[0])
    }
    @Test fun ohmForR() = assertEquals(10.0, f("Ohm").solve(mapOf("V" to 230.0, "I" to 23.0)).second, 1e-12)
    @Test fun keForSpeed() { assertEquals(3.0, f("Kinetic").solve(mapOf("KE" to 18.0, "m" to 4.0)).second, 1e-12); assertEquals(18.0, f("Kinetic").solve(mapOf("v" to 3.0, "m" to 4.0)).second, 1e-12) }
    @Test fun speedForTime() = assertEquals(4.0, f("Speed").solve(mapOf("v" to 25.0, "d" to 100.0)).second, 1e-12)
    @Test fun newFormulas() {
        // 70 kg x 9.81 = 686.7 N; 2 A for 30 s = 60 C; period 0.02 s -> 50 Hz; 50 Hz -> 0.02 s
        assertEquals(686.7, f("Weight").solve(mapOf("m" to 70.0)).second, 1e-9)
        assertEquals(60.0, f("Charge").solve(mapOf("I" to 2.0, "t" to 30.0)).second, 1e-12)
        assertEquals(50.0, f("Frequency").solve(mapOf("T" to 0.02)).second, 1e-9); assertEquals(0.02, f("Frequency").solve(mapOf("f" to 50.0)).second, 1e-12)
        assertEquals(5.0, f("Potential").solve(mapOf("PE" to 98.1, "m" to 2.0)).second, 1e-12)
    }
    @Test fun tinyAndHugeValues() {
        // Light: 3 x 10^8 m/s at 6 x 10^14 Hz has wavelength 3e8 / 6e14 = 5 x 10^-7 m (it used to show as 0.000001).
        val s = buildSpec()
        val o = s.compute(s.defaults() + mapOf("f" to f("Waves").title, "known" to "v = 3e8, f = 6e14"))
        assertEquals("lambda (wavelength)" to "5 × 10^-7 m", o.items[0])
        assertEquals(listOf("300,000,000", "6 × 10^14", "5 × 10^-7"), o.rows.map { it[2] })
        assertEquals("0.0025", show(0.0025)); assertEquals("2 × 10^-7", show(2e-7)); assertEquals("1 × 10^-4", show(9.99996e-5)); assertEquals("-1.5 × 10^13", show(-1.5e13))
    }
    @Test fun textbookGravity() {
        // With g = 10: 70 kg weighs 700 N; 2 kg raised 5 m stores 2 x 10 x 5 = 100 J.
        val s = buildSpec()
        val w = s.compute(s.defaults() + mapOf("f" to f("Weight").title, "known" to "m = 70", "g" to "10"))
        assertEquals("700 N", w.items[0].second); assertEquals("Weight: W = m × g (g = 10)", w.items[1].second)
        assertEquals(100.0, f("Potential").solve(mapOf("m" to 2.0, "h" to 5.0), 10.0).second, 1e-12)
        assertEquals("Ohm's law: V = I × R", s.compute(s.defaults() + mapOf("f" to f("Ohm").title, "known" to "I = 2, R = 5", "g" to "10")).items[1].second)
    }
    @Test fun caseInsensitive() = assertEquals(setOf("KE", "m"), parseKnown("ke=1, M=2", f("Kinetic")).keys)
    @Test fun twoMissing() { assertThrows(InputError::class.java) { f("Ohm").solve(mapOf("V" to 1.0)) }; assertThrows(InputError::class.java) { f("Ohm").solve(mapOf("V" to 1.0, "I" to 1.0, "R" to 1.0)) } }
    @Test fun badInput() {
        val s = buildSpec()
        assertThrows(InputError::class.java) { s.compute(s.defaults() + ("known" to "x = 2")) }
        assertThrows(InputError::class.java) { s.compute(s.defaults() + ("known" to "m = 2, m = 3")) }
        assertThrows(InputError::class.java) { s.compute(s.defaults() + ("known" to "m = -2")) }
        assertThrows(InputError::class.java) { s.compute(s.defaults() + ("known" to "m 2")) }
        assertThrows(InputError::class.java) { s.compute(s.defaults() + ("g" to "0")) }
        assertThrows(InputError::class.java) { s.compute(s.defaults() + ("known" to "m = 3,000")) }
    }
}
