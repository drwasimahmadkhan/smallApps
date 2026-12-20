package com.smallapps.timezonehelper

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val s = buildSpec()
    private fun run(vararg m: Pair<String, String>) = s.compute(mapOf("home" to "Karachi / Lahore", "when" to "2026-01-15 14:00", "other" to "London") + m)
    @Test fun londonWinter() {
        // Karachi is UTC+5, London UTC+0 in January: 2 PM in Karachi is 9 AM in London.
        val o = run(); val r = o.rows.first { it[0] == "London" }
        assertEquals("Thu 15 Jan, 9:00 AM", r[1]); assertEquals("-5:00", r[2]); assertEquals("work hours", r[3])
        assertEquals("Thu 15 Jan, 9:00 AM", o.items[1].second)
        // London 9-5 is Karachi 2 PM-10 PM; Karachi work ends at 5 PM -> overlap 2 PM to 5 PM
        assertEquals("2:00 PM to 5:00 PM", o.items[2].second)
    }
    @Test fun dst() { val r = run("when" to "2026-07-15 14:00").rows.first { it[0] == "London" }; assertEquals("-4:00", r[2]); assertEquals("1:00 PM to 5:00 PM", run("when" to "2026-07-15 14:00").items[2].second) }
    @Test fun halfHour() {
        val r = run("when" to "2026-07-15 14:00").rows.first { it[0].startsWith("Delhi") }; assertEquals("+0:30", r[2])
        // Delhi is 30 minutes ahead: both in work hours 9:00 AM to 4:30 PM Karachi time
        assertEquals("9:00 AM to 4:30 PM", run("other" to "Delhi / Mumbai").items[2].second)
    }
    @Test fun workHoursEndAtFive() {
        // 17:30 in Karachi is past the 9:00-17:00 work window, even though overlap only checks up to 16:59.
        val r = run("when" to "2026-01-15 17:30").rows.first { it[0] == "Karachi / Lahore" }
        assertEquals("awake", r[3])
        val before = run("when" to "2026-01-15 16:30").rows.first { it[0] == "Karachi / Lahore" }
        assertEquals("work hours", before[3])
    }
    @Test fun noOverlap() { assertEquals("No overlap that day", run("other" to "Los Angeles").items[2].second); assertEquals("night", run().rows.first { it[0] == "Los Angeles" }[3]) }
    @Test fun bad() {
        assertThrows(InputError::class.java) { s.compute(mapOf("home" to "Dubai", "when" to "tomorrow", "other" to "London")) }
        assertThrows(InputError::class.java) { run("other" to "Mars") }
        assertThrows(InputError::class.java) { run("home" to "Atlantis") }
    }
}
