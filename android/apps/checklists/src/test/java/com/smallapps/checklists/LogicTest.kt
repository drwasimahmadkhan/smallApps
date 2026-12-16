package com.smallapps.checklists

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + m) }

    @Test fun defaults() {
        // 8 items in 3 sections; ticks 1, 2 and 4 -> 3 of 8 = 37.5%, rounded to 38%. Doors (1, 2) is complete; next is item 3.
        val o = run()
        assertEquals("Before leaving home", o.items[0].first)
        assertEquals("3 of 8 done (38%)", o.items[0].second)
        assertEquals("5", o.items[1].second)
        assertEquals("3. Switch off geyser", o.items[2].second)
        assertEquals("Doors (1 of 3)", o.items[3].second)
        assertEquals(listOf("6", "Wallet and CNIC", "Take with you", "To do"), o.rows[5])
        assertEquals("Done", o.rows[3][3])
    }

    @Test fun leftOnlyAndReuse() {
        assertEquals(listOf("3", "5", "6", "7", "8"), run(mapOf("leftOnly" to "true")).rows.map { it[0] })
        val fresh = run(mapOf("done" to ""))
        assertEquals("0 of 8 done (0%)", fresh.items[0].second); assertEquals("None yet (0 of 3)", fresh.items[3].second)
        val all = run(mapOf("done" to "1-8"))
        assertEquals("All done", all.items[2].second); assertTrue(all.note.startsWith("Everything is ticked"))
    }

    @Test fun noSections() {
        val o = run(mapOf("items" to "Milk\nBread\n- Eggs", "done" to "3 3, 1", "name" to ""))
        assertEquals("Checklist", o.items[0].first); assertEquals("2 of 3 done (67%)", o.items[0].second)
        assertEquals(listOf("3", "Eggs", "General", "Done"), o.rows[2])
    }

    @Test fun ticks() { assertEquals(setOf(1, 2, 3, 5), parseTicks("1 - 3; 5", 5)); assertEquals(emptySet<Int>(), parseTicks("  ", 5)) }

    @Test fun bad() {
        assertThrows(InputError::class.java) { parseItems("# Only a heading") }
        assertThrows(InputError::class.java) { parseItems("#\nItem") }
        assertThrows(InputError::class.java) { parseTicks("9", 8) }
        assertThrows(InputError::class.java) { parseTicks("5-2", 8) }
        val e = assertThrows(InputError::class.java) { parseTicks("two", 8) }
        assertTrue(e.message!!.contains("two"))
    }
}
