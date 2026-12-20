package com.smallapps.parkingspotsaver

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("now" to "16:25") + m) }

    @Test fun defaults() {
        // 14:20 to 16:25 = 2 h 05 min, 3 started hours = 50 + 2 x 30 = Rs 110. Paid 3 h, so the ticket runs to 17:20: 55 min left.
        val o = run()
        assertEquals("2 h 05 min (since 14:20)", o.items[1].second)
        assertEquals("Rs 110", o.items[2].second)
        assertEquals("55 min left, until 17:20", o.items[3].second)
        assertEquals("Add where you are to see the distance", o.items[4].second)
        assertEquals("Map link to the car:\nhttps://maps.google.com/?q=31.469700,74.272800", o.text)
        assertEquals(listOf(listOf("17:20", "3", "Rs 110"), listOf("18:20", "4", "Rs 140"), listOf("19:20", "5", "Rs 170"), listOf("20:20", "6", "Rs 200")), o.rows)
    }

    @Test fun walkBack() {
        // From 31.4720, 74.2700 to the car: 0.0023 deg south = 255.8 m; 0.0028 deg east x cos(31.47 deg) = 265.6 m;
        // straight line about 368.7 m (shown as 370 m), bearing about 134 deg = south-east; 368.7 / 83.3 m a minute = 4.4, so 5 min.
        val o = run(mapOf("me" to "31.4720, 74.2700"))
        assertEquals("370 m to the south-east, about 5 min on foot", o.items[4].second)
        val (d, b) = distanceAndBearing(31.4720 to 74.2700, 31.4697 to 74.2728)
        assertEquals(368.7, d, 0.5); assertEquals(133.9, b, 0.5)
        // One degree of latitude along a meridian is about 111.2 km, due north.
        val n = distanceAndBearing(0.0 to 0.0, 1.0 to 0.0); assertEquals(111195.0, n.first, 5.0); assertEquals("north", compass(n.second))
        assertEquals("west", compass(270.0)); assertEquals("north", compass(350.0))
        assertEquals("You are at the car", run(mapOf("me" to "31.4697, 74.2728")).items[4].second)
    }

    @Test fun midnightCapAndClock() {
        // 23:30 to 00:45 is 1 h 15 min, 2 hours = Rs 80; a 1-hour ticket ran out at 00:30, 15 min ago.
        val o = run(mapOf("parked" to "11:30 pm", "now" to "00:45", "paid" to "1"))
        assertEquals("1 h 15 min (since 23:30)", o.items[1].second); assertEquals("Rs 80", o.items[2].second)
        assertEquals("Ran out 15 min ago, at 00:30 (next day)", o.items[3].second)
        // 5 h 10 min = 6 hours = 50 + 5 x 30 = 200, capped at 150.
        assertEquals("Rs 150 (daily cap)", run(mapOf("parked" to "08:00", "now" to "13:10", "cap" to "150")).items[2].second)
        assertEquals("No time limit", run(mapOf("paid" to "0")).items[3].second)
        assertEquals(5, parseTime("12:05 am", "t")); assertEquals(750, parseTime("12:30 PM", "t")); assertEquals(860, parseTime("2:20 pm", "t"))
        assertEquals(50.0, fee(0, 50.0, 30.0, 0.0), 0.0); assertEquals(50.0, fee(60, 50.0, 30.0, 0.0), 0.0); assertEquals(80.0, fee(61, 50.0, 30.0, 0.0), 0.0)
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { run(mapOf("place" to "  ")) }
        assertThrows(InputError::class.java) { run(mapOf("parked" to "25:00")) }
        assertThrows(InputError::class.java) { run(mapOf("parked" to "13:00 pm")) }
        assertThrows(InputError::class.java) { run(mapOf("now" to "4pm")) }
        assertThrows(InputError::class.java) { run(mapOf("paid" to "1,5")) }
        assertThrows(InputError::class.java) { run(mapOf("paid" to "30")) }
        assertThrows(InputError::class.java) { run(mapOf("first" to "-50")) }
        assertThrows(InputError::class.java) { run(mapOf("car" to "91, 74")) }
        assertThrows(InputError::class.java) { run(mapOf("car" to "31.4697")) }
        val e = assertThrows(InputError::class.java) { run(mapOf("car" to "", "me" to "31.47, 74.27")) }
        assertEquals("Add the car's location too, to see how far it is.", e.message)
    }
}
