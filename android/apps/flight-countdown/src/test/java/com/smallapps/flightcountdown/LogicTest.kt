package com.smallapps.flightcountdown

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test

class LogicTest {
    private val base = mapOf("date" to "2026-12-20", "time" to "21:40", "early" to "3 (international)", "drive" to "45", "nowDate" to "2026-12-16", "nowTime" to "13:00")
    @Test fun countdown() {
        // 16 Dec 13:00 -> 20 Dec 21:40 = 4 d 8 h 40 min. Reach by 18:40, leave by 17:55 (4 d 4 h 55 min from now).
        val o = buildSpec().compute(base)
        assertEquals("4 d 8 h 40 min", o.items[0].second); assertEquals("Sun 20 Dec, 17:55", o.items[1].second); assertEquals("4 d 4 h 55 min", o.items[2].second)
        assertEquals("Sun 20 Dec, 18:40", o.items[3].second); assertEquals("Sat 19 Dec, 21:40", o.items[4].second); assertEquals("Sun 20 Dec, 20:40", o.items[5].second)
    }
    @Test fun domestic() { val o = buildSpec().compute(base + ("early" to "2 (domestic)") + ("drive" to "0")); assertEquals("Sun 20 Dec, 19:40", o.items[1].second) }
    @Test fun overMidnight() { val o = buildSpec().compute(base + ("time" to "02:15") + ("early" to "4 (Hajj, Umrah or busy season)")); assertEquals("Sat 19 Dec, 21:30", o.items[1].second) }
    @Test fun late() {
        // Leave-by time is 17:55; at 19:00 that was 1 h 5 min ago; departure 21:40 is 2 h 40 min away.
        val o = buildSpec().compute(base + ("nowDate" to "2026-12-20") + ("nowTime" to "19:00"))
        assertEquals("Leave now (1 h 5 min late)", o.items[2].second); assertEquals("2 h 40 min", o.items[0].second)
        assertEquals("Leave now", buildSpec().compute(base + ("nowDate" to "2026-12-20") + ("nowTime" to "17:55")).items[2].second)
    }
    @Test fun departed() {
        // Now 21 Dec 13:00 is 15 h 20 min after 20 Dec 21:40.
        val o = buildSpec().compute(base + ("nowDate" to "2026-12-21"))
        assertEquals("Departed 15 h 20 min ago", o.items[0].second); assertEquals("—", o.items[2].second)
        assertEquals("Departing now", buildSpec().compute(base + ("nowDate" to "2026-12-20") + ("nowTime" to "21:40")).items[0].second)
        assertEquals("1 d 2 h 0 min ago", span(java.time.Duration.ofMinutes(-1560)))
    }
    @Test fun badTime() {
        assertThrows(InputError::class.java) { buildSpec().compute(base + ("time" to "9pm")) }
        assertThrows(InputError::class.java) { buildSpec().compute(base + ("time" to "24:00")) }
        assertThrows(InputError::class.java) { buildSpec().compute(base + ("drive" to "-5")) }
        assertThrows(InputError::class.java) { buildSpec().compute(base + ("nowDate" to "")) }
        assertThrows(InputError::class.java) { buildSpec().compute(base + ("date" to "2026-02-30")) }
        val e = assertThrows(InputError::class.java) { buildSpec().compute(base + ("time" to "21:60")) }
        assertEquals("Departure time is not a real time; use 00:00 to 23:59.", e.message)
    }
}
