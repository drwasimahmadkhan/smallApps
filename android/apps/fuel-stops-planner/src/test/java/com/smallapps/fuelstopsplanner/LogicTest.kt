package com.smallapps.fuelstopsplanner

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    @Test fun lahoreKarachi() {
        // 40 L x 85% x 13 km/L = 442 km per tank; 1200 km - 442 = 758, / 442 = 1.7 -> 2 stops; 1200 / 13 = 92.3 L
        val p = plan(1200.0, 13.0, 40.0, 100.0, 15.0, 265.0); assertEquals(442.0, p.stopEvery, 1e-9); assertEquals(2, p.stops); assertEquals(92.3, p.litres, 0.05); assertEquals(24461.5, p.cost, 0.1)
    }
    @Test fun screen() {
        // stops at km 442 and 884; fuel to buy 92.31 - 34 = 58.3 L
        val s = buildSpec(); val o = s.compute(s.defaults())
        assertEquals("2", o.items[0].second); assertEquals("24,462", o.items[2].second); assertEquals("km 442", o.items[4].second); assertEquals("58.3 L", o.items[5].second)
        assertEquals(listOf(listOf("1", "442"), listOf("2", "884")), o.rows)
    }
    @Test fun short() { assertEquals(0, plan(100.0, 13.0, 40.0, 100.0, 15.0, 1.0).stops); val s = buildSpec(); assertEquals("Not needed", s.compute(s.defaults() + ("km" to "100")).items[4].second) }
    @Test fun halfTank() { assertEquals(1, plan(400.0, 13.0, 40.0, 50.0, 15.0, 1.0).stops); val s = buildSpec(); assertEquals("Before you leave", s.compute(s.defaults() + ("start" to "25") + ("reserve" to "25")).items[4].second) }
    @Test fun emptyStartAndLongTrip() {
        // A quarter tank with a 25% reserve gives 0 km before the first stop: fill up before leaving,
        // then 1,200 / 442 = 2.7 -> 3 stops, at km 0, 442 and 884.
        val s = buildSpec(); val o = s.compute(s.defaults() + ("start" to "25") + ("reserve" to "25"))
        // With a 25% reserve, a full tank gives 40 x 0.75 x 13 = 390 km; 1,200 / 390 = 3.08 -> 4 stops.
        assertEquals("4", o.items[0].second); assertEquals(listOf("1", "0 (before you leave)"), o.rows[0]); assertEquals(listOf("2", "390"), o.rows[1])
        // 50,000 km: 442 km on the first tank, then (50,000 - 442) / 442 = 112.1 -> 113 stops; only 30 are listed.
        val far = s.compute(s.defaults() + ("km" to "50,000"))
        assertEquals("113", far.items[0].second); assertEquals(30, far.rows.size); assertTrue(far.note.startsWith("First 30 of 113 stops shown."))
    }
    @Test fun bad() {
        val s = buildSpec()
        assertThrows(InputError::class.java) { s.compute(s.defaults() + ("km" to "0")) }
        assertThrows(InputError::class.java) { s.compute(s.defaults() + ("avg" to "0.5")) }
        assertThrows(InputError::class.java) { s.compute(s.defaults() + ("tank" to "lots")) }
        assertThrows(InputError::class.java) { s.compute(s.defaults() + ("km" to "60000")) }
        val e = assertThrows(InputError::class.java) { s.compute(s.defaults() + ("price" to "-1")) }
        assertEquals("Fuel price must be at least 0.", e.message)
    }
}
