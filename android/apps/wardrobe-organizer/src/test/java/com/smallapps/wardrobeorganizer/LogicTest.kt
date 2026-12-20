package com.smallapps.wardrobeorganizer

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.LocalDate

class LogicTest {
    private val today = LocalDate.parse("2026-12-16")
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("today" to "2026-12-16") + m) }

    @Test fun defaults() {
        // 7 items; Western 2 and one each of the rest. Not worn since 16 Dec 2025 or earlier: party suit (Aug 2025), khussa (never), sweater (Jan 2025).
        // Value 3,600 + 12,000 + 6,000 + 4,000 + 2,500 + 2,400 = 30,500 (joggers unpriced).
        // Per wear: lawn 3,600/18 = 200, party 12,000/2 = 6,000, shawl 200, jeans 4,000/40 = 100, sweater 2,400/8 = 300.
        val o = run()
        assertEquals("7 items in 6 categories", o.items[0].second)
        assertEquals("Western 2, Formal 1, Shalwar kameez 1, Shawl 1, Shoes 1, Sportswear 1", o.items[1].second)
        assertEquals("3: Embroidered party suit, Khussa (golden), Blue sweater", o.items[2].second)
        assertEquals("Ready for winter", o.items[3].first); assertEquals("6 items", o.items[3].second)
        assertEquals("Rs 30,500 (6 of 7 priced)", o.items[4].second)
        assertEquals("Black jeans: Rs 100 a wear", o.items[5].second)
        assertEquals("Embroidered party suit: Rs 6,000 a wear", o.items[6].second)
        assertEquals(listOf("Khussa (golden)", "Shoes", "All", "Never", "0", "—"), o.rows[4])
    }

    @Test fun filtersAndSeason() {
        val stale = run(mapOf("show" to "Not worn lately"))
        assertEquals(listOf("Embroidered party suit", "Khussa (golden)", "Blue sweater"), stale.rows.map { it[0] })
        val summer = run(mapOf("season" to "Summer", "show" to "For this season"))
        assertEquals("5 items", summer.items[3].second) // lawn suit plus the four "All" pieces
        assertFalse(summer.rows.any { it[2] == "Winter" })
    }

    @Test fun idleBoundary() {
        // Worn exactly 12 months ago today counts as idle; a day later does not.
        val c = parseClothes("Kurta, Kurta, Summer, 2025-12-16, 3", today)[0]
        assertTrue(idle(c, today, 12))
        assertFalse(idle(c.copy(lastWorn = LocalDate.parse("2025-12-17")), today, 12))
        assertEquals("1: Khussa (golden)", run(mapOf("months" to "36")).items[2].second)
        assertEquals(null, parseClothes("Kurta, Kurta, both, never, 0, 1500", today)[0].perWear)
    }

    @Test fun badInput() {
        val e = assertThrows(InputError::class.java) { parseClothes("Kurta, Kurta, Spring, never", today) }
        assertTrue(e.message!!.contains("Summer, Winter or All"))
        assertThrows(InputError::class.java) { parseClothes("Kurta, Kurta, Summer, 2026-12-20, 2", today) }
        assertThrows(InputError::class.java) { parseClothes("Kurta, Kurta, Summer, never, 5", today) }
        assertThrows(InputError::class.java) { parseClothes("Kurta, Kurta, Summer, never, 0, abc", today) }
        assertThrows(InputError::class.java) { parseClothes("Kurta, Summer", today) }
        assertThrows(InputError::class.java) { run(mapOf("list" to "")) }
        assertThrows(InputError::class.java) { run(mapOf("months" to "0")) }
    }

    @Test fun groupedNumbersAreRead() {
        val c = parseClothes("Wedding sherwani, Formal, Winter, 2026-02-14, 3, 1,25,000", LocalDate.of(2026, 12, 16))[0]
        assertEquals(3, c.wears); assertEquals(125000.0, c.price!!, 0.0)
    }
}
