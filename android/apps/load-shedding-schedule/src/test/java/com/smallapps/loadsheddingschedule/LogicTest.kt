package com.smallapps.loadsheddingschedule

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String>) = buildSpec().let { it.compute(it.defaults() + m) }

    @Test fun beforeACut() {
        // Cuts 07:00-08:00 (1 h), 12:00-13:00 (1 h), 16:30-18:00 (1.5 h), 23:00-00:30 (1.5 h) = 5 h off, 19 h on.
        // At 11:15 the power is on; the 12:00 cut is 45 min away, so get ready at 11:30, 15 min from now.
        // Gaps with power: 08:00-12:00 4 h, 13:00-16:30 3.5 h, 18:00-23:00 5 h, 00:30-07:00 6.5 h (the longest).
        val o = run(mapOf("now" to "11:15"))
        assertEquals("On", o.items[0].second)
        assertEquals("12:00 to 13:00, in 45 min", o.items[1].second)
        assertEquals("11:30 (in 15 min). Charge phones and fill water", o.items[2].second)
        assertEquals("5 h (19 h with power)", o.items[3].second)
        assertEquals("00:30 to 07:00 (6 h 30 min)", o.items[4].second)
        assertEquals("Enough for every cut (longest 1 h 30 min)", o.items[5].second)
        assertEquals(listOf("Over for today", "Next, in 45 min", "In 5 h 15 min", "In 11 h 45 min"), o.rows.map { it[3] })
        assertEquals(listOf("23:00", "00:30", "1 h 30 min", "In 11 h 45 min"), o.rows[3])
    }

    @Test fun duringACut() {
        // 12:20 is inside 12:00-13:00: back at 13:00 in 40 min; the next cut 16:30 is 40 min + 3 h 30 min = 4 h 10 min away.
        val o = run(mapOf("now" to "12:20"))
        assertEquals("Off until 13:00 (back in 40 min)", o.items[0].second)
        assertEquals("16:30 to 18:00, in 4 h 10 min", o.items[1].second)
        assertEquals("Now", o.rows[1][3]); assertEquals("Next, in 4 h 10 min", o.rows[2][3])
    }

    @Test fun pastMidnight() {
        // 00:10 is inside the 23:00-00:30 cut: back in 20 min, then the 07:00 cut is 6 h 20 min later = 6 h 50 min from now.
        val o = run(mapOf("now" to "00:10", "ups" to "1"))
        assertEquals("Off until 00:30 (back in 20 min)", o.items[0].second)
        assertEquals("07:00 to 08:00, in 6 h 50 min", o.items[1].second)
        assertEquals("Short by 30 min in the 16:30 cut", o.items[5].second)
        assertEquals("Now", o.rows[3][3]); assertEquals("Next, in 6 h 50 min", o.rows[0][3])
        // At 23:30 a 01:00 cut is the next one, even though today's 01:00 is over.
        val late = run(mapOf("slots" to "01:00-02:00\n12:00-13:00", "now" to "23:30"))
        assertEquals("01:00 to 02:00, in 1 h 30 min", late.items[1].second); assertEquals("Next, in 1 h 30 min", late.rows[0][3])
    }

    @Test fun warnWindowAndOneSlot() {
        assertEquals("Now: the cut starts in 45 min. Charge phones and fill water", run(mapOf("now" to "11:15", "warn" to "60")).items[2].second)
        // One cut 14:00-16:00 at 17:00: next is tomorrow 14:00, 21 h away; power on for the other 22 h.
        val o = run(mapOf("slots" to "14:00 to 16:00", "now" to "17:00", "ups" to "0"))
        assertEquals("14:00 to 16:00, in 21 h", o.items[1].second)
        assertEquals("16:00 to 14:00 (22 h)", o.items[4].second)
        assertEquals("No UPS: the longest cut is 2 h", o.items[5].second)
        assertEquals(1170, parseTime("19.30", "x")); assertEquals(1440, parseTime("24:00", "x", end = true))
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { parseSlots("") }
        assertThrows(InputError::class.java) { parseSlots("12:00-13:00\n12:30-14:00") }
        assertThrows(InputError::class.java) { parseSlots("23:00-01:00\n00:30-02:00") }
        assertThrows(InputError::class.java) { parseSlots("25:00-26:00") }
        assertThrows(InputError::class.java) { parseSlots("12:00-12:00") }
        assertThrows(InputError::class.java) { parseSlots("noon to 1pm") }
        assertThrows(InputError::class.java) { run(mapOf("now" to "9")) }
        assertThrows(InputError::class.java) { run(mapOf("now" to "24:00")) }
        assertThrows(InputError::class.java) { run(mapOf("now" to "10:00", "warn" to "-5")) }
    }
}
