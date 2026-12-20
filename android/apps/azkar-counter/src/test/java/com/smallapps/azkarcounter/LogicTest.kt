package com.smallapps.azkarcounter

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap(), recorded: String = "") =
        buildSpec { recorded }.let { it.compute(it.defaults() + ("today" to "2026-12-17") + m) }

    @Test fun listsFollowTheBook() {
        // Shared: 1+3+3+3+1+3+3+7 = 24, Tahlil 10, Tasbih 100, Salawat 10 -> 144; each set adds one dhikr said 3 times -> 147.
        val m = azkar(AzkarSet.MORNING); val e = azkar(AzkarSet.EVENING)
        assertEquals(12, m.size); assertEquals(12, e.size)
        assertEquals(147, m.sumOf { it.times }); assertEquals(147, e.sumOf { it.times })
        assertTrue(m.any { it.name.startsWith("Praise as many") }); assertFalse(e.any { it.name.startsWith("Praise as many") })
        assertTrue(e.any { it.name.startsWith("Refuge") }); assertFalse(m.any { it.name.startsWith("Refuge") })
        assertEquals(AzkarSet.MORNING, defaultSet(5)); assertEquals(AzkarSet.EVENING, defaultSet(12)); assertEquals(AzkarSet.EVENING, defaultSet(23))
    }

    @Test fun tappingMovesThroughTheList() {
        val list = listOf(Dhikr("A", "a", 3), Dhikr("B", "b", 1))
        var p = Place(0, 0)
        p = advance(p, list); assertEquals(Place(0, 1), p)
        p = advance(advance(p, list), list); assertEquals(Place(1, 0), p) // third A moves on to B
        p = advance(p, list); assertEquals(Place(2, 0), p) // B once: set done
        assertEquals(Place(2, 0), advance(p, list)) // taps after the end change nothing
        assertEquals(Place(1, 0), undo(p, list))
        assertEquals(Place(0, 2), undo(Place(1, 0), list))
        assertEquals(Place(0, 0), undo(Place(0, 0), list))
        // Morning list, 40 into the Tasbih (index 10): 100 - 40 + Salawat 10 = 70 to go.
        assertEquals(70, left(Place(10, 40), azkar(AzkarSet.MORNING)))
        assertEquals(147, left(Place(0, 0), azkar(AzkarSet.MORNING)))
        assertEquals(0, left(Place(12, 0), azkar(AzkarSet.MORNING)))
    }

    @Test fun streaksFromTheLog() {
        // Log: 12, 13 both; 14 morning only; 15, 16 both; nothing yet on the 17th.
        // Both: 16, 15 (14 has no evening) = 2. Morning: 16 back to 12 = 5. Evening: 16, 15 = 2.
        // 11 to 17 Dec: mornings 12-16 = 5, evenings 12, 13, 15, 16 = 4.
        val o = run()
        assertEquals("Morning: Not yet today · Evening: Not yet today", o.items[0].second)
        assertEquals("2 days of 7, finish today to keep it going", o.items[1].second)
        assertEquals("5 days / 2 days", o.items[2].second)
        assertEquals("Morning 5 of 7, evening 4 of 7", o.items[3].second)
        assertEquals("Morning list" to "12 adhkar, 147 recitations", o.items[4])
        assertEquals(listOf("Today", "–", "–"), o.rows[0])
        assertEquals(listOf("Wed 16", "✓", "✓"), o.rows[1])
        assertEquals(listOf("Mon 14", "✓", "–"), o.rows[3])
    }

    @Test fun setsFinishedOnTheCounterCount() {
        val o = run(mapOf("goal" to "3"), recorded = "2026-12-17, morning\n2026-12-17, evening")
        assertEquals("Morning: Done today · Evening: Done today", o.items[0].second)
        assertEquals("3 days (goal of 3 met)", o.items[1].second)
        assertTrue(run(mapOf("set" to "Evening")).text!!.contains("Refuge in His perfect words × 3"))
        assertEquals("0 days of 7", run(mapOf("log" to "")).items[1].second)
    }

    @Test fun badInputIsRefused() {
        assertThrows(InputError::class.java) { run(mapOf("log" to "2026-12-18, both")) }
        val e = assertThrows(InputError::class.java) { run(mapOf("log" to "2026-12-10, night")) }
        assertTrue(e.message!!.contains("morning, evening or both"))
        assertThrows(InputError::class.java) { run(mapOf("log" to "16-12-2026, both")) }
        assertThrows(InputError::class.java) { run(mapOf("goal" to "0")) }
    }
}
