package com.smallapps.formulabook

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    private fun run(f: String, a: String = "", b: String = "", c: String = "") = spec.compute(mapOf("f" to f, "a" to a, "b" to b, "c" to c))
    private fun answer(f: String, a: String = "", b: String = "", c: String = "") = run(f, a, b, c).items.first { it.first == "Answer" }.second

    @Test fun quadratic() {
        // x² − 5x + 6 = (x − 3)(x − 2); discriminant 25 − 24 = 1.
        val o = spec.compute(spec.defaults())
        assertEquals("x = (−b ± √(b² − 4ac)) / 2a", o.items[0].second)
        assertEquals("x = 3 or x = 2", o.items[2].second); assertEquals("1", o.items[3].second)
        // x² + 2x + 5: discriminant 4 − 20 = −16, so −1 ± 2i. x² − 4x + 4 = (x − 2)².
        assertEquals("x = -1 ± 2i (no real roots)", answer("Quadratic equation roots", "1", "2", "5"))
        assertEquals("x = 2 (one repeated root)", answer("Quadratic equation roots", "1", "-4", "4"))
        assertEquals("x = 2", answer("Quadratic equation roots", "0", "3", "-6")) // 3x − 6 = 0
    }

    @Test fun mathFormulas() {
        assertEquals("c = 5", answer("Hypotenuse (Pythagoras)", "3", "4"))
        assertEquals("A = 6 square units", answer("Area of a triangle (Heron)", "3", "4", "5")) // s = 6, √(6·3·2·1) = 6
        assertEquals("A = 153.938 square units", answer("Area of a circle", "7")) // π × 49 = 153.93804
        assertEquals("SI = Rs 18,000", answer("Simple interest", "50000", "12", "3")) // 50,000 × 12 × 3 / 100
        assertEquals("A = Rs 121,000", answer("Compound interest (yearly)", "100000", "10", "2")) // 100,000 × 1.1²
    }

    @Test fun physicsFormulas() {
        val speed = run("Speed", "100", "9.58")
        assertEquals("v = 10.4384 m/s", speed.items[2].second); assertEquals("37.5783", speed.items[3].second) // 100 / 9.58 = 10.43841; × 3.6
        assertEquals("s = 44.1 m", answer("Second equation of motion", "0", "9.8", "3")) // ½ × 9.8 × 9
        assertEquals("KE = 200,000 J", answer("Kinetic energy", "1000", "20")) // ½ × 1000 × 400
        assertEquals("V = 220 V", answer("Ohm's law and power", "2", "110"))
        assertEquals("PE = 490 J", answer("Potential energy", "10", "5")) // 10 × 9.8 × 5
        assertEquals("1.2340 × 10^-5", show(0.00001234))
    }

    @Test fun badInput() {
        val e = assertThrows(InputError::class.java) { run("Speed", "100", "0") }
        assertTrue(e.message!!.contains("Value b (time t) must be greater than 0"))
        assertThrows(InputError::class.java) { run("Area of a circle", "-2") }
        assertThrows(InputError::class.java) { run("Area of a circle", "seven") }
        assertThrows(InputError::class.java) { run("Area of a triangle (Heron)", "1", "2", "3") }
        assertThrows(InputError::class.java) { run("Quadratic equation roots", "0", "0", "4") }
        assertThrows(InputError::class.java) { run("No such formula", "1") }
        // Unused inputs are ignored: Speed takes only a and b.
        assertEquals("v = 5 m/s", answer("Speed", "10", "2", "not a number"))
    }
}
