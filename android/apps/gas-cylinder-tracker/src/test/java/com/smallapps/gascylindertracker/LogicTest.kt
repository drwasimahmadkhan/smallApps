package com.smallapps.gascylindertracker

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    // Gaps: 20 Aug -> 24 Sep = 35, 24 Sep -> 27 Oct = 33, 27 Oct -> 2 Dec = 36 days; 104 days / 3 = 34.67,
    // next refill 35 days after 2 December 2026 = 6 January 2027.
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("today" to "2026-12-16") + m) }

    @Test fun next() {
        val o = run(); assertEquals("Wednesday, 6 January 2027", o.items[0].second); assertEquals("21", o.items[1].second); assertEquals("34.7 days", o.items[2].second)
        // 11.8 / 34.667 = 0.34 kg a day; 365 / 34.667 = 10.5 refills a year
        assertEquals("0.34 kg", o.items[3].second); assertEquals("33 and 36 days", o.items[4].second); assertEquals("10.5", o.items[5].second)
        assertEquals(listOf("2026-09-24", "2026-10-27", "33", "3,200"), o.rows[1])
    }

    @Test fun cost() {
        // 3 used cylinders x 3,200 = 9,600 over 104 days = 92.31 a day: 2,769 a month, 33,692 a year.
        val o = run(); assertEquals("Cost per month" to "2,769", o.items[6]); assertEquals("33,692", o.items[7].second); assertEquals("3,200", o.items[8].second)
        assertEquals(6, run(mapOf("price" to "")).items.size)
    }

    @Test fun pricePerRefill() {
        // 3,000 + 3,300 + 3,600 = 9,900 for the three used cylinders over 104 days = 95.19 a day:
        // x 30 = 2,855.8 -> 2,856 a month, x 365 = 34,745 a year. The next one is budgeted at the last price, 3,500.
        val o = run(mapOf("price" to "", "dates" to "2026-08-20, 3,000\n2026-09-24, 3,300\n2026-10-27, 3,600\n2026-12-02, 3,500"))
        assertEquals("2,856", o.items[6].second); assertEquals("34,745", o.items[7].second); assertEquals("3,500", o.items[8].second)
        // A missing price with no usual price: no cost, and a note saying why.
        val part = run(mapOf("price" to "", "dates" to "2026-08-20, 3,000\n2026-09-24\n2026-10-27"))
        assertTrue(part.note.startsWith("Add a usual price")); assertEquals(6, part.items.size)
    }

    @Test fun dueDates() {
        assertEquals("Due today", run(mapOf("today" to "2027-01-06")).items[1].second)
        assertEquals("Due 1 day ago", run(mapOf("today" to "2027-01-07")).items[1].second)
        assertEquals("Due 4 days ago", run(mapOf("today" to "2027-01-10")).items[1].second)
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { run(mapOf("dates" to "2026-01-01")) }
        assertThrows(InputError::class.java) { run(mapOf("price" to "cheap")) }
        assertThrows(InputError::class.java) { run(mapOf("kg" to "0")) }
        assertThrows(InputError::class.java) { run(mapOf("dates" to "2026-01-01, 3,2,00\n2026-02-01")) }
        val dup = assertThrows(InputError::class.java) { run(mapOf("dates" to "2026-01-01\n2026-01-01")) }
        assertEquals("2026-01-01 is listed twice. Write each refill once.", dup.message)
        val future = assertThrows(InputError::class.java) { run(mapOf("dates" to "2026-11-01\n2026-12-20")) }
        assertEquals("Line 2: 2026-12-20 is after today.", future.message)
    }
}
