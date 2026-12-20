package com.smallapps.hoursworkedlog

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    private fun run(m: Map<String, String>) = spec.compute(spec.defaults() + m)
    @Test fun defaults() {
        // Mon 09:00-18:15 = 555 - 60 = 495; Tue 640 - 45 = 595; Wed 515 - 60 = 455; Thu 670 - 60 = 610; Fri 240.
        // Total 2,395 min = 39 h 55; overtime over 480: 15 + 115 + 130 = 260 = 4 h 20; normal 2,135 = 35 h 35; average 479 min.
        val o = spec.compute(spec.defaults())
        assertEquals("39 h 55 min", o.items[0].second); assertEquals("4 h 20 min", o.items[1].second); assertEquals("35 h 35 min", o.items[2].second)
        assertEquals("7 h 59 min", o.items[3].second); assertEquals("5", o.items[4].second); assertEquals(5, o.items.size)
        assertEquals(listOf("Thu", "10 h 10 min", "2 h 10 min"), o.rows[3])
        assertEquals(listOf("Fri", "4 h 0 min", "0 h 0 min"), o.rows[4])
    }
    @Test fun pay() {
        // 10 h on one day: 8 h x 500 = 4,000 plus 2 h x 500 x 1.5 = 1,500, total 5,500.
        val o = run(mapOf("log" to "Mon, 09:00, 19:00, 0", "rate" to "500"))
        assertEquals("Pay for normal time" to "4,000.00", o.items[5]); assertEquals("Overtime pay" to "1,500.00", o.items[6]); assertEquals("Total pay" to "5,500.00", o.items[7])
        // Double time: 2 h x 500 x 2 = 2,000 extra.
        assertEquals("6,000.00", run(mapOf("log" to "Mon, 09:00, 19:00, 0", "rate" to "500", "ot" to "2")).items[7].second)
    }
    @Test fun nightShiftAndAverageRounding() {
        // 22:00 to 07:00 is 9 h past midnight, minus a 60 minute break = 8 h.
        assertEquals("8 h 0 min", run(mapOf("log" to "Sat, 22:00, 07:00, 60")).items[0].second)
        // 7 h 30 and 8 h 01 average 7 h 45.5 min, shown as 7 h 46 (nearest minute).
        assertEquals("7 h 46 min", run(mapOf("log" to "A, 09:00, 16:30\nB, 09:00, 17:01")).items[3].second)
        // Half-hour normal day: 7.5 h = 450 min, so 8 h worked has 30 min overtime.
        assertEquals("0 h 30 min", run(mapOf("log" to "A, 09:00, 17:00", "normal" to "7.5")).items[1].second)
    }
    @Test fun bad() {
        val e = assertThrows(InputError::class.java) { run(mapOf("log" to "Mon, 09:00, 10:00, 90")) }
        assertTrue(e.message!!.contains("longer than the shift"))
        assertTrue(assertThrows(InputError::class.java) { run(mapOf("log" to "Mon, 09:00, 09:00, 0")) }.message!!.contains("the same"))
        assertThrows(InputError::class.java) { run(mapOf("log" to "Mon, 9am, 17:00")) }
        assertThrows(InputError::class.java) { run(mapOf("log" to "Mon, 24:00, 17:00")) }
        assertThrows(InputError::class.java) { run(mapOf("rate" to "five hundred")) }
        assertThrows(InputError::class.java) { run(mapOf("ot" to "0.5")) }
        assertThrows(InputError::class.java) { run(mapOf("log" to "")) }
    }
}
