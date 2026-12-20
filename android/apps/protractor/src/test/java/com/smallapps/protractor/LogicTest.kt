package com.smallapps.protractor

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + m) }

    @Test fun onScreenArms() {
        // Vertex (100, 100). A point to the right is 0°, straight up the screen (smaller y) is 90°, left 180°, down 270°.
        assertEquals(0.0, armAngle(100.0, 100.0, 200.0, 100.0), 1e-9)
        assertEquals(90.0, armAngle(100.0, 100.0, 100.0, 0.0), 1e-9)
        assertEquals(270.0, armAngle(100.0, 100.0, 100.0, 150.0), 1e-9)
        assertEquals(45.0, armAngle(100.0, 100.0, 150.0, 50.0), 1e-9)
        assertEquals(60.0, between(10.0, 70.0), 1e-9)
        assertEquals(20.0, between(350.0, 10.0), 1e-9)
        assertEquals(180.0, between(0.0, 180.0), 1e-9)
        assertEquals(1, nearerArm(0.0, 90.0, 80.0)); assertEquals(0, nearerArm(0.0, 90.0, 350.0))
    }

    @Test fun phoneEdgeAngle() {
        // Long edge on a 30° slope, screen facing you: gravity (9.81 cos 30, 9.81 sin 30, 0) -> 30°.
        assertEquals(30.0, edgeAngle(8.4957, 4.905, 0.0)!!, 0.001)
        assertEquals(0.0, edgeAngle(-9.81, 0.0, 0.0)!!, 1e-9)
        assertEquals(90.0, edgeAngle(0.0, 9.81, 0.0)!!, 1e-9)
        assertNull(edgeAngle(0.0, 0.0, 9.81)) // lying flat
        assertNull(edgeAngle(1.0, 1.0, 1.0)) // shaking / free fall
    }

    @Test fun cornerCheck() {
        // 1.2, 1.6, 2.05: cos C = (1.44 + 2.56 - 4.2025) / 3.84 = -0.05273 -> 93.02°; a square corner needs sqrt(1.44 + 2.56) = 2.
        val o = run()
        assertEquals("93.02°", o.items[0].second)
        assertEquals("Wider than square by 3.02°", o.items[1].second)
        assertEquals("2", o.items[2].second)
        assertEquals("0.05 longer", o.items[3].second)
        assertEquals("35.77° (at the end of B) and 51.21° (at the end of A)", o.items[4].second)
        // 3-4-5 is exactly square; the other angles are atan(3/4) = 36.87° and 53.13°.
        val r = run(mapOf("a" to "3", "b" to "4", "c" to "5"))
        assertEquals("90.00°", r.items[0].second); assertEquals("Square (within 0.5°)", r.items[1].second)
        assertEquals("The 90° length", r.items[3].second)
        assertEquals("36.87° (at the end of B) and 53.13° (at the end of A)", r.items[4].second)
        // 3, 4, 4.9: cos C = (9 + 16 - 24.01) / 24 = 0.04125 -> 87.64°, 0.1 short.
        val t = run(mapOf("a" to "3", "b" to "4", "c" to "4.9"))
        assertEquals("Tighter than square by 2.36°", t.items[1].second); assertEquals("0.1 shorter", t.items[3].second)
    }

    @Test fun badInputIsRefused() {
        val e = assertThrows(InputError::class.java) { run(mapOf("c" to "3")) }
        assertTrue(e.message!!.contains("cannot make a triangle"))
        assertThrows(InputError::class.java) { run(mapOf("a" to "0")) }
        assertThrows(InputError::class.java) { run(mapOf("b" to "-1")) }
        assertThrows(InputError::class.java) { run(mapOf("c" to "two")) }
        assertThrows(InputError::class.java) { run(mapOf("tol" to "45")) }
    }
}
