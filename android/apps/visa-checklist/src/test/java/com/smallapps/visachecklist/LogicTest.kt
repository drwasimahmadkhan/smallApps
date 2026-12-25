package com.smallapps.visachecklist

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.LocalDate

class LogicTest {
    private val s = buildSpec()
    private fun run(m: Map<String, String> = emptyMap()) = s.compute(s.defaults() + ("today" to "2026-12-16") + m)

    // Travel Mon 15 Mar 2027. Counting back 15 weekdays from Fri 12 Mar: 12, 11, 10, 9, 8, 5, 4, 3, 2, 1 Mar, 26, 25, 24, 23, 22 Feb -> apply by Mon 22 Feb,
    // 68 days after 16 Dec 2026. Return 29 Mar + 6 months = 29 Sep 2027, but the passport ends 10 Aug 2027, so it is too short.
    @Test fun defaults() {
        val o = run()
        assertEquals("0 of 17", o.items[0].second)
        assertEquals("1. Passport with at least 2 blank pages, valid long enough (see the passport check)", o.items[1].second)
        assertEquals("Too short: valid to 2027-08-10 but must last until 2027-09-29. Renew it first", o.items[2].second)
        assertEquals("2027-02-22 (in 68 days), for 15 working days of processing before you fly", o.items[3].second)
        assertEquals("15 days, leaving in 89 days", o.items[4].second)
        assertEquals("2026-06-16 to 2026-12-16", o.items[5].second)
    }

    @Test fun ticksAndExtras() {
        val o = run(mapOf("ready" to "1-7, 9", "extra" to "Fingerprint appointment slip", "expiry" to "2030-01-01"))
        assertEquals("8 of 18", o.items[0].second); assertEquals("8. Bank statement for the last 6 months, stamped by the bank", o.items[1].second)
        assertEquals(listOf("18", "Fingerprint appointment slip", "To do"), o.rows[17]); assertEquals("Ready", o.rows[8][2])
        assertTrue(o.items[2].second.startsWith("OK: valid to 2030-01-01"))
        assertEquals("18 of 18, all set", run(mapOf("ready" to "1-18", "extra" to "Slip")).items[0].second)
    }

    @Test fun typesAndDeadlines() {
        assertTrue(documents("Umrah").contains("Meningitis ACWY vaccination certificate (required by Saudi Arabia)"))
        assertTrue(documents(TYPES[6]).any { it.contains("EUR 30,000") })
        assertEquals(LocalDate.of(2027, 3, 12), applyBy(LocalDate.of(2027, 3, 15), 1)) // Friday before a Monday flight
        val late = run(mapOf("travel" to "2026-12-28", "back" to "2027-01-05", "processing" to "15"))
        assertTrue(late.items[3].second.contains("already late by"))
        assertEquals("Expired on 2026-12-01: renew it before anything else", run(mapOf("expiry" to "2026-12-01")).items[2].second)
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { run(mapOf("back" to "2027-03-01")) }
        assertThrows(InputError::class.java) { run(mapOf("ready" to "40")) }
        assertThrows(InputError::class.java) { run(mapOf("ready" to "5-2")) }
        assertThrows(InputError::class.java) { run(mapOf("processing" to "-3")) }
        val e = assertThrows(InputError::class.java) { run(mapOf("travel" to "next week")) }
        assertEquals("Enter Travel date as YYYY-MM-DD.", e.message)
    }

    @Test fun tripThatHasStartedDoesNotLeaveInMinusDays() {
        // 15 to 29 March is 15 days. On 20 March the trip left 5 days ago; on 15 March it leaves today; on 14 March tomorrow.
        assertEquals("15 days, left 5 days ago", run(mapOf("today" to "2027-03-20")).items[4].second)
        assertEquals("15 days, leaving today", run(mapOf("today" to "2027-03-15")).items[4].second)
        assertEquals("15 days, leaving in 1 day", run(mapOf("today" to "2027-03-14")).items[4].second)
        assertEquals("1 day, left 1 day ago", run(mapOf("today" to "2027-03-16", "back" to "2027-03-15")).items[4].second)
    }
}
