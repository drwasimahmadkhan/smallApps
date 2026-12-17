package com.smallapps.compass

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + m) }
    private fun h(a: DoubleArray, m: DoubleArray) = heading(a, m)!!

    @Test fun headingFromSensorVectors() {
        val flat = doubleArrayOf(0.0, 0.0, 9.81)
        // Field 20 µT north, 40 µT down. Top of phone to north: field along +y -> 0°.
        assertEquals(0.0, h(flat, doubleArrayOf(0.0, 20.0, -40.0)), 1e-9)
        // Top to east: north is on the phone's left (-x) -> 90°. Top to south -> 180°. Top to west -> 270°.
        assertEquals(90.0, h(flat, doubleArrayOf(-20.0, 0.0, -40.0)), 1e-9)
        assertEquals(180.0, h(flat, doubleArrayOf(0.0, -20.0, -40.0)), 1e-9)
        assertEquals(270.0, h(flat, doubleArrayOf(20.0, 0.0, -40.0)), 1e-9)
        // Top raised 30° while facing north: gravity (0, 9.81 sin 30, 9.81 cos 30); field
        // y = 20 cos 30 - 40 sin 30 = -2.679, z = -20 sin 30 - 40 cos 30 = -44.641. Tilt must not change the heading.
        val tilted = doubleArrayOf(0.0, 4.905, 8.4957)
        assertEquals(0.0, h(tilted, doubleArrayOf(0.0, -2.679, -44.641)), 0.01)
        // Free fall, or a field straight along gravity, gives no direction.
        assertNull(heading(doubleArrayOf(0.0, 0.0, 0.2), doubleArrayOf(0.0, 20.0, -40.0)))
        assertNull(heading(flat, doubleArrayOf(0.0, 0.0, -50.0)))
    }

    @Test fun anglesWrapAndNames() {
        assertEquals(0.0, smooth(359.0, 1.0, 0.5), 1e-9)
        assertEquals(355.0, smooth(10.0, 340.0, 0.5), 1e-9)
        assertEquals(20.0, turn(350.0, 10.0), 1e-9); assertEquals(-20.0, turn(10.0, 350.0), 1e-9)
        assertEquals("Turn 20° right", turnHint(350.0, 10.0)); assertEquals("Straight ahead", turnHint(90.0, 90.3))
        assertEquals("N", point16(11.24)); assertEquals("NNE", point16(11.25))
        assertEquals("NNW", point16(348.74)); assertEquals("N", point16(348.75)); assertEquals("SW", point16(225.0))
        assertEquals(270.0, screenHeading(180.0, 1), 1e-9); assertEquals(90.0, screenHeading(0.0, 1), 1e-9)
        assertTrue(fieldDisturbed(120.0)); assertTrue(!fieldDisturbed(48.0))
    }

    @Test fun greatCircleByHand() {
        // Equator, 0° to 90° E: due east, a quarter of the circumference = pi/2 x 6371 = 10,007.5 km.
        assertEquals(90.0, bearing(0.0, 0.0, 0.0, 90.0), 1e-9)
        assertEquals(10007.54, distanceKm(0.0, 0.0, 0.0, 90.0), 0.01)
        // 10° due north along a meridian: 10/360 x 2 pi x 6371 = 1,111.95 km.
        assertEquals(0.0, bearing(0.0, 0.0, 10.0, 0.0), 1e-9)
        assertEquals(1111.95, distanceKm(0.0, 0.0, 10.0, 0.0), 0.01)
    }

    @Test fun defaultsLahoreToKaaba() {
        // Lahore to the Kaaba: 260.4° (published Qibla for Lahore about 260°), about 3,598 km.
        val o = run()
        assertEquals("260.4° W", o.items[0].second)
        assertEquals("3,598 km", o.items[2].second)
        assertEquals("90.0° E", o.items[3].second)
        assertEquals("270.0° W", o.items[4].second)
        // Declination 2° east: magnetic = true - 2 -> 258.4° WSW; reading 90 magnetic = 92.0° true.
        val d = run(mapOf("decl" to "2"))
        assertEquals("258.4° WSW", d.items[1].second)
        assertEquals("92.0° E", d.items[3].second)
        assertEquals("You are at the target", run(mapOf("tlat" to "31.5204", "tlon" to "74.3587")).items[0].second)
    }

    @Test fun badInputIsRefused() {
        val e = assertThrows(InputError::class.java) { run(mapOf("lat" to "95")) }
        assertTrue(e.message!!.contains("at most 90"))
        assertThrows(InputError::class.java) { run(mapOf("lon" to "74,3587")) }
        assertThrows(InputError::class.java) { run(mapOf("reading" to "-5")) }
        assertThrows(InputError::class.java) { run(mapOf("decl" to "abc")) }
        assertThrows(InputError::class.java) { run(mapOf("lat" to "90")) }
    }
}
