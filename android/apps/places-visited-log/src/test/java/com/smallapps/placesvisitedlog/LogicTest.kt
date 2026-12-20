package com.smallapps.placesvisitedlog

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test
import java.time.LocalDate

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("today" to "2026-12-16") + m) }

    @Test fun defaults() {
        // 6 visits: Murree, Lahore twice, Dubai, Skardu, Istanbul = 5 cities in Pakistan, UAE, Turkey. In 2026: Lahore (Apr), Istanbul (Nov).
        // Lahore stars (5 + 4) / 2 = 4.5; Skardu and Istanbul 5. Istanbul 5 Nov to 16 Dec = 25 + 16 = 41 days.
        val o = run()
        assertEquals("5 cities in 3 countries, 6 visits", o.items[0].second)
        assertEquals("2 visits: Lahore, Istanbul", o.items[1].second)
        assertEquals("Lahore (2 visits)", o.items[2].second)
        assertEquals("Istanbul, Skardu (5 of 5)", o.items[3].second)
        assertEquals("Istanbul, 41 days ago (2026-11-05)", o.items[4].second)
        assertEquals("Murree, 2024-06-14", o.items[5].second)
        assertEquals("Pakistan (3 cities), UAE (1 city), Turkey (1 city)", o.items[6].second)
        assertEquals(listOf("Istanbul", "Lahore", "Skardu", "Dubai", "Murree"), o.rows.map { it[0] })
        assertEquals(listOf("Lahore", "Pakistan", "2", "2026-04-20", "4.5", "Wedding, Anarkali shopping / Badshahi Mosque at night, food street"), o.rows[1])
    }

    @Test fun sorting() {
        assertEquals(listOf("Lahore", "Istanbul", "Skardu", "Dubai", "Murree"), run(mapOf("sort" to "Most visited")).rows.map { it[0] })
        assertEquals(listOf("Istanbul", "Skardu", "Lahore", "Dubai", "Murree"), run(mapOf("sort" to "Best rated")).rows.map { it[0] })
        assertEquals(listOf("Dubai", "Istanbul", "Lahore", "Murree", "Skardu"), run(mapOf("sort" to "A to Z")).rows.map { it[0] })
    }

    @Test fun search() {
        val o = run(mapOf("search" to "Mosque"))
        assertEquals(listOf("Istanbul", "Lahore"), o.rows.map { it[0] }); assertEquals("2 of 5 places match \"Mosque\"", o.items[7].second)
        assertEquals(3, run(mapOf("search" to "pakistan")).rows.size)
        assertEquals("Nothing matches that search.", run(mapOf("search" to "Paris")).note)
    }

    @Test fun onePlaceNoStars() {
        val o = run(mapOf("log" to "2026-12-16, Hunza, Pakistan\n2025-01-01, hunza, pakistan, , Cherry blossom"))
        assertEquals("1 city in 1 country, 2 visits", o.items[0].second); assertEquals("No stars given yet", o.items[3].second)
        assertEquals("Hunza, today (2026-12-16)", o.items[4].second); assertEquals("—", o.rows[0][4]); assertEquals("1 visit: Hunza", o.items[1].second)
    }

    @Test fun bad() {
        val today = LocalDate.parse("2026-12-16")
        assertThrows(InputError::class.java) { parseVisits("", today) }
        assertThrows(InputError::class.java) { parseVisits("2026-12-20, Karachi, Pakistan", today) }
        assertThrows(InputError::class.java) { parseVisits("2026-02-30, Karachi, Pakistan", today) }
        assertThrows(InputError::class.java) { parseVisits("2026-02-03, Karachi, Pakistan, 6", today) }
        assertThrows(InputError::class.java) { parseVisits("2026-02-03, Karachi, Pakistan, good", today) }
        assertThrows(InputError::class.java) { parseVisits("2026-02-03, Karachi", today) }
    }
}
