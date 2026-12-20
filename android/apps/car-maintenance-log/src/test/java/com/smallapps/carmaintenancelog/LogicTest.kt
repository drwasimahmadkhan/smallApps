package com.smallapps.carmaintenancelog

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    val d = spec.defaults() + ("today" to "2026-12-16")
    @Test fun defaults() {
        // Oil: 48,200 + 5,000 - 52,900 = 300 km left = 6 days at 1,500 km/month -> 22 Dec, due soon.
        // Air filter: 2,900 km over -> 59 days ago = 18 Oct. Brakes 2,100 km -> 43 days -> 28 Jan.
        val o = spec.compute(d)
        assertEquals("Air filter, Battery", o.items[0].second); assertEquals("Engine oil", o.items[1].second); assertEquals("Brake pads by 2027-01-28", o.items[2].second)
        assertEquals(listOf("Engine oil", "300 km left", "2026-12-22", "Due soon"), o.rows.first { it[0] == "Engine oil" })
        assertEquals(listOf("Brake pads", "2,100 km left", "2027-01-28", "OK"), o.rows.first { it[0] == "Brake pads" })
        assertEquals(listOf("Air filter", "2,900 km over", "2026-10-18", "Overdue"), o.rows[0])
        assertEquals(listOf("Tuning", "7,100 km left", "2027-04-05", "OK"), o.rows.first { it[0] == "Tuning" })
    }
    @Test fun timeOnly() { val o = spec.compute(d + ("list" to "Token tax, 0, -, 2026-07-01, 12")); assertEquals(listOf("Token tax", "—", "2027-07-01", "OK"), o.rows[0]) }
    @Test fun dateDue() {
        // 2026-01-10 + 12 months = 2027-01-10, 25 days after 16 Dec: within 30 days, so due soon; 2026-02-10 + 12 is 56 days away: OK.
        assertEquals(listOf("Insurance", "—", "2027-01-10", "Due soon"), spec.compute(d + ("list" to "Insurance, 0, -, 2026-01-10, 12")).rows[0])
        assertEquals("OK", spec.compute(d + ("list" to "Insurance, 0, -, 2026-02-10, 12")).rows[0][3])
    }
    @Test fun bad() {
        assertThrows(InputError::class.java) { parseServices("Oil, 100, -, 2026-01-01, -") }
        assertThrows(InputError::class.java) { spec.compute(d + ("list" to "Oil, 60000, 5000, 2026-01-01, 6")) }
        assertThrows(InputError::class.java) { spec.compute(d + ("perMonth" to "0")) }
        // A last-done date after today is a typo, not a service done in the future.
        val f = assertThrows(InputError::class.java) { spec.compute(d + ("list" to "Engine oil, 48200, 5000, 2027-01-10, 6")) }
        assertTrue(f.message!!.contains("after today"))
        // A tiny monthly distance would push the km due date thousands of years ahead; it is refused instead.
        assertThrows(InputError::class.java) { spec.compute(d + ("perMonth" to "0.001")) }
        assertThrows(InputError::class.java) { spec.compute(d + ("list" to "Engine oil, 48200, 5000, 2026-09-10, 6.5")) }
    }

    @Test fun groupedKmAreRead() {
        val s = parseServices("Engine oil, 48,200, 5,000, 2026-09-10, 6")[0]
        assertEquals(48200.0, s.lastKm, 0.0); assertEquals(5000.0, s.everyKm!!, 0.0)
        // Written without spaces the five fields are still found: 48,200 | 5,000.
        val t = parseServices("Engine oil,48,200,5,000,2026-09-10,6")[0]
        assertEquals(48200.0, t.lastKm, 0.0); assertEquals(5000.0, t.everyKm!!, 0.0)
    }
}
