package com.smallapps.worldclockmobile

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("when" to "2026-12-16 15:30") + m) }

    @Test fun defaults() {
        // 3:30 PM in Karachi (UTC+5) is 10:30 UTC: Dubai 2:30 PM, London 10:30 AM (GMT in winter), New York and Toronto 5:30 AM (UTC-5),
        // Riyadh 1:30 PM, Sydney 9:30 PM (UTC+11 summer time).
        val o = run()
        assertEquals("Wed 16 Dec, 3:30 PM (Karachi)", o.items[0].second)
        assertEquals("Ammi Abbu, Ahmed bhai, Sara, Riyadh, Sydney", o.items[1].second)
        assertEquals("Office client, Cousin Hina", o.items[2].second)
        assertEquals("Sydney (+6:00), Office client (-10:00)", o.items[3].second)
        assertEquals(listOf("Ahmed bhai", "Wed 16 Dec, 2:30 PM", "Today", "-1:00", "Work hours"), o.rows[1])
        assertEquals(listOf("Office client", "Wed 16 Dec, 5:30 AM", "Today", "-10:00", "Probably asleep"), o.rows[3])
        assertEquals(listOf("Sydney", "Wed 16 Dec, 9:30 PM", "Today", "+6:00", "Awake"), o.rows[6])
    }

    @Test fun acrossMidnight() {
        // 11:30 PM in Karachi is 5:30 AM next day in Sydney; 8:00 AM in Karachi is 7:00 PM the day before in Los Angeles (UTC-8).
        val o = run(mapOf("when" to "2026-12-16 23:30", "h24" to "true", "list" to "Sydney\nNew York"))
        assertEquals(listOf("Sydney", "Thu 17 Dec, 05:30", "Tomorrow", "+6:00", "Probably asleep"), o.rows[0])
        assertEquals(listOf("New York", "Wed 16 Dec, 13:30", "Today", "-10:00", "Work hours"), o.rows[1])
        val la = run(mapOf("when" to "2026-12-16 08:00", "list" to "Los Angeles"))
        assertEquals("Tue 15 Dec, 7:00 PM", la.rows[0][1]); assertEquals("Yesterday", la.rows[0][2])
    }

    @Test fun summerTimeAndOddOffsets() {
        // On 1 July London is on BST (UTC+1) and New York on EDT (UTC-4): noon in Karachi is 8 AM and 3 AM.
        val o = run(mapOf("when" to "2026-07-01 12:00", "list" to "London\nNew York\nKathmandu\nTeam = Europe/Oslo"))
        assertEquals("-4:00", o.rows[0][3]); assertEquals("-9:00", o.rows[1][3])
        assertEquals("+0:45", o.rows[2][3]) // Nepal is UTC+5:45
        assertEquals(listOf("Team", "Wed 1 Jul, 9:00 AM"), o.rows[3].take(2)) // Oslo summer time UTC+2
        assertEquals("Wed 1 Jul, 12:00 PM (Lahore)", run(mapOf("when" to "2026-07-01 12:00", "home" to "Lahore")).items[0].second)
    }

    @Test fun badInput() {
        val e = assertThrows(InputError::class.java) { parseClocks("Atlantis") }
        assertTrue(e.message!!.contains("not in the city list"))
        assertThrows(InputError::class.java) { parseClocks("Asia/Nowhere") }
        assertThrows(InputError::class.java) { parseClocks("a = b = c") }
        assertThrows(InputError::class.java) { parseClocks(" ") }
        assertThrows(InputError::class.java) { run(mapOf("when" to "16/12/2026 3pm")) }
        assertThrows(InputError::class.java) { run(mapOf("when" to "2026-02-30 10:00")) }
        assertThrows(InputError::class.java) { run(mapOf("home" to "Gotham")) }
    }
}
