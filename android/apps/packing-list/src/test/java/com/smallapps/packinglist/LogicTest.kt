package com.smallapps.packinglist

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val s = buildSpec()
    private fun run(m: Map<String, String> = emptyMap()) = s.compute(s.defaults() + m)

    // Tags "cold flight", 4 days: the 6 "always" items, the jacket and cap (cold) and the neck pillow (flight) = 9 items.
    // Grouped by bag in first-seen order: Handbag 3, Suitcase 1 + 4 + 4 + 1 + 1 = 11 pieces, Backpack 1.
    @Test fun defaults() {
        val o = run()
        assertEquals("0 of 9 items (0%)", o.items[0].second)
        assertEquals("1. Passport and CNIC, 4. Toothbrush and paste, 5. Shalwar kameez", o.items[1].second)
        assertEquals("Phone and charger, Medicines", o.items[2].second)
        assertEquals("Handbag 3, Suitcase 11, Backpack 1", o.items[3].second)
        assertEquals(listOf("2", "Phone and charger (last minute)", "1", "Handbag", "To pack"), o.rows[1])
        assertEquals(listOf("5", "Shalwar kameez", "4", "Suitcase", "To pack"), o.rows[4])
        assertEquals(listOf("9", "Neck pillow", "1", "Backpack", "To pack"), o.rows[8])
    }

    @Test fun packingProgress() {
        val o = run(mapOf("packed" to "1, 4-9"))
        assertEquals("7 of 9 items (78%)", o.items[0].second)
        assertEquals("Nothing, apart from last-minute things", o.items[1].second)
        assertEquals("Phone and charger, Medicines", o.items[2].second)
        assertEquals("Nothing left", run(mapOf("packed" to "1-9")).items[2].second)
    }

    @Test fun otherTripTags() {
        // Umrah + work for 10 days: 6 always items + laptop + prayer mat + ihram; per-day clothes become 10 each.
        val o = run(mapOf("tags" to "umrah, work ski", "days" to "10"))
        assertEquals(9, o.rows.size); assertEquals("ski", o.items[4].second)
        assertEquals("10", o.rows.first { it[1] == "Socks" }[2]); assertEquals("2", o.rows.first { it[1] == "Ihram" }[2])
        assertTrue(o.rows.none { it[1] == "Warm jacket" })
        assertEquals(99, tripList(parseMaster("Tissues, always, Bag, 5/day"), emptySet(), 30)[0].qty) // capped at 99
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { parseMaster("") }
        assertThrows(InputError::class.java) { parseMaster("Jacket, cold") }
        assertThrows(InputError::class.java) { parseMaster("Jacket, cold, Bag, two") }
        assertThrows(InputError::class.java) { parseMaster("Jacket, cold!, Bag") }
        assertThrows(InputError::class.java) { parseMaster("Jacket, cold, Bag\njacket, hot, Bag") }
        assertThrows(InputError::class.java) { run(mapOf("packed" to "12")) }
        val e = assertThrows(InputError::class.java) { run(mapOf("days" to "0")) }
        assertEquals("Days away must be at least 1.", e.message)
    }
}
