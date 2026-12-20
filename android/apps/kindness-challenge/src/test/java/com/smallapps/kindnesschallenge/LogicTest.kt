package com.smallapps.kindnesschallenge

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    private fun run(m: Map<String, String> = emptyMap()) = spec.compute(spec.defaults() + ("today" to "2026-12-16") + m)

    @Test fun progressOnDay16() {
        assertEquals(32, ALL.size); assertEquals(32, ALL.toSet().size)
        // 1 to 16 December is day 16. Start 2026-12-01 is epoch day 20,788; 20,788 + 15 = 20,803, mod 32 = 3:
        // the 4th act of the mixed list, the first Online idea.
        val o = run()
        assertEquals("Day 16 of 30: Send a kind message to a friend you have not talked to in a while.", o.items[0].second)
        assertEquals("14 of 15 days marked (93%)", o.items[1].second) // one N in 15 letters; 14/15 = 93.3%
        assertEquals("11 days", o.items[2].second) // days 5 to 15
        assertEquals("11 days", o.items[3].second)
        assertEquals("15 including today", o.items[4].second)
        assertEquals(30, o.rows.size)
        // Day 1: 20,788 mod 32 = 20 -> item 20 = place 20 mod 4 = 0 (home), its 6th idea.
        assertEquals(listOf("1", "2026-12-01", "Let someone else choose what to cook or watch tonight.", "✓ Done"), o.rows[0])
        assertEquals("✗ Missed", o.rows[3][3]); assertEquals("Today", o.rows[15][3]); assertEquals("", o.rows[16][3])
        assertEquals("2026-12-30", o.rows[29][1])
    }

    @Test fun gapsPlacesAndStreaks() {
        val g = run(mapOf("done" to "YYYYYYYYYYYYY")) // 13 letters: 14 and 15 December not marked
        assertEquals("0 (2 days not marked)", g.items[2].second)
        assertEquals("Not marked", g.rows[13][3])
        assertEquals("1 day", run(mapOf("done" to "YYYYYYYYYYYYYNY")).items[2].second) // N on day 14, Y on day 15
        assertEquals(3, bestStreak("YYNYYYNY")); assertEquals(0, bestStreak("NNN"))
        // At home only (8 ideas): 20,803 mod 8 = 3 -> the 4th home idea.
        assertTrue(run(mapOf("place" to "At home")).items[0].second.endsWith("Tell a family member one thing you admire about them."))
        val today = run(mapOf("done" to "YYYNYYYYYYYYYYYY")) // today marked too: 16 letters
        assertEquals("12 days", today.items[2].second)
        assertEquals("✓ Done", today.rows[15][3])
    }

    @Test fun beforeAndAfter() {
        val early = run(mapOf("today" to "2026-11-29", "done" to ""))
        assertTrue(early.items[0].second.startsWith("Starts Tuesday, 1 December 2026, in 2 days. Day 1: Let someone else choose"))
        assertEquals("30 (all of them)", early.items[4].second)
        assertEquals("None marked yet", early.items[1].second)
        val late = run(mapOf("today" to "2027-01-05"))
        assertEquals("Finished on Wednesday, 30 December 2026. Set a new start date for another round.", late.items[0].second)
        assertEquals("0 (15 days not marked)", late.items[2].second) // days 16 to 30 were never marked
        assertEquals("0", late.items[4].second)
        assertEquals("7 days", run(mapOf("today" to "2026-12-07", "length" to "7", "done" to "YYYYYYY")).items[2].second)
    }

    @Test fun badInput() {
        val e = assertThrows(InputError::class.java) { run(mapOf("done" to "YYYYYYYYYYYYYYYYY")) } // 17 letters on day 16
        assertTrue(e.message!!.contains("only 16 days have begun"))
        assertThrows(InputError::class.java) { run(mapOf("done" to "YYX")) }
        assertThrows(InputError::class.java) { run(mapOf("today" to "2026-11-29")) } // marks before the start
        assertThrows(InputError::class.java) { run(mapOf("length" to "0")) }
        assertThrows(InputError::class.java) { run(mapOf("length" to "thirty")) }
        assertThrows(InputError::class.java) { run(mapOf("start" to "2026-02-29")) }
    }
}
