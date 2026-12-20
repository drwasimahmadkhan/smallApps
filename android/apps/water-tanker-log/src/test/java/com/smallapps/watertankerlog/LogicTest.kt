package com.smallapps.watertankerlog

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test

class LogicTest {
    private val s = buildSpec()
    private val d = s.defaults() + mapOf("today" to "2026-12-16", "month" to "2026-12")
    @Test fun defaults() {
        // December: 5,500 + 5,500 = 11,000 for 6,000 gallons. Last tanker 12 Dec, 3,000 gal / 250 a day = 12 days -> 24 Dec, 8 days away.
        // Gaps 12, 13, 12, 11, 11, 11 = 70 / 6 = 11.7 days. All: 33,800 for 20,000 gal = 1,690 per 1,000.
        // Price per 1,000: first 1,500, last 1,833.33 -> +22.2%.
        val o = s.compute(d)
        assertEquals("11,000", o.items[0].second); assertEquals("2 (6,000 gallons)", o.items[1].second)
        assertEquals("2026-12-24 (in 8 days)", o.items[2].second); assertEquals("11.7", o.items[3].second)
        assertEquals("1,690", o.items[4].second); assertEquals("+22.2%", o.items[5].second)
        assertEquals("33,800 for 7 tankers", o.items[6].second)
        assertEquals(listOf("2026-10", "3", "9,000", "14,000", "1,556"), o.rows[0]); assertEquals(listOf("2026-11", "2", "5,000", "8,800", "1,760"), o.rows[1])
    }
    @Test fun gapGuess() {
        // Without a daily use: average gap 11.67 rounds to 12 days after 12 Dec = 24 Dec; on 30 Dec that is 6 days ago.
        val o = s.compute(d + mapOf("use" to "", "today" to "2026-12-30"))
        assertEquals("2026-12-24 (6 days ago)", o.items[2].second)
    }
    @Test fun single() {
        val o = s.compute(mapOf("log" to "2026-12-01, 2000, 3000", "month" to "2026-11", "use" to "", "today" to "2026-12-02"))
        assertEquals("0", o.items[0].second); assertEquals("Add a daily use or a second delivery", o.items[2].second); assertEquals("—", o.items[5].second)
        assertEquals("1,500", o.items[4].second)
    }
    @Test fun bad() {
        assertThrows(InputError::class.java) { parseTankers("2026-12-01, 0, 3000") }
        assertThrows(InputError::class.java) { parseTankers("2026-12-01, 3000") }
        assertThrows(InputError::class.java) { parseTankers("") }
        assertThrows(InputError::class.java) { s.compute(d + ("month" to "December")) }
        val e = assertThrows(InputError::class.java) { s.compute(d + ("use" to "-5")) }
        assertEquals("Water used per day must be greater than 0.", e.message)
    }

    @Test fun groupedNumbersAreRead() {
        val t = parseTankers("2026-12-01, 3,000, 5,500")[0]
        assertEquals(3000.0, t.gallons, 0.0); assertEquals(5500.0, t.price, 0.0)
    }
}
