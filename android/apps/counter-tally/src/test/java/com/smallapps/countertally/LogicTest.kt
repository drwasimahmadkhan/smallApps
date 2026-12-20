package com.smallapps.countertally

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap(), saved: String = "") =
        buildSpec { saved }.let { it.compute(it.defaults() + m) }

    @Test fun defaultsAddUpSameNames() {
        // Gate A 120 + 64 = 184, Gate B 95, Gate C 41: total 320 of a 400 target -> 80 to go, 80%.
        // Shares: 184/320 = 57.5%, 95/320 = 29.6875% -> 29.7%, 41/320 = 12.8125% -> 12.8%.
        val o = run()
        assertEquals("320", o.items[0].second)
        assertEquals("80 to go (80% of 400)", o.items[1].second)
        assertEquals("Gate A, 184 (57.5%)", o.items[2].second)
        assertEquals("3 from 4 lines", o.items[3].second)
        assertEquals(listOf("Gate A", "184", "57.5%"), o.rows[0])
        assertEquals(listOf("Gate B", "95", "29.7%"), o.rows[1])
        assertEquals(listOf("Gate C", "41", "12.8%"), o.rows[2])
    }

    @Test fun savedCountsAndRupees() {
        // 320 typed + 30 saved = 350 at Rs 500 = Rs 175,000. Over a 300 target by 50: 350/300 = 116.7% -> 117%.
        val o = run(mapOf("price" to "500", "target" to "300"), saved = "Gate D, 30")
        assertEquals("350", o.items[0].second)
        assertEquals("Over by 50 (117% of 300)", o.items[1].second)
        assertEquals("Value" to "Rs 175,000 at Rs 500 each", o.items[2])
        assertEquals("4 from 5 lines (1 saved from the tap counter)", o.items[4].second)
        assertEquals(listOf("Gate D", "30", "8.6%", "15,000"), o.rows[3])
        // Unticking the box leaves the saved count out.
        assertEquals("320", run(mapOf("useSaved" to "false"), saved = "Gate D, 30").items[0].second)
    }

    @Test fun tapAndPace() {
        assertEquals(6, tap(5, 1))
        assertEquals(0, tap(0, -1))
        assertEquals(MAX_COUNT, tap(MAX_COUNT, 1))
        assertEquals(15.0, perMinute(30, 1_000, 121_000)!!, 1e-9) // 30 in 2 minutes
        assertNull(perMinute(5, 1_000, 6_000)) // only 5 seconds
        assertNull(perMinute(0, 1_000, 600_000))
        assertEquals("Truck 2", cleanName("  Truck,  2 "))
        assertEquals("Tap counter", cleanName(" , "))
    }

    @Test fun emptyAndExactTarget() {
        val empty = run(mapOf("sheet" to "", "target" to "0"))
        assertEquals("0", empty.items[0].second)
        assertEquals("No target set", empty.items[1].second)
        assertEquals("Nothing counted yet", empty.items[2].second)
        assertEquals("Target reached exactly (1,200)", run(mapOf("sheet" to "Cartons, 1,200", "target" to "1200")).items[1].second)
        // "Gate 2,50" with no space: name Gate 2, count 50 (not one field "Gate 2,50"); 1,05,000 is one lakh five thousand.
        assertEquals(listOf(Tally("Gate 2", 50, 1), Tally("Bags", 105000, 1)), parseSheet("Gate 2,50\nBags, 1,05,000"))
    }

    @Test fun badInputIsRefused() {
        val e = assertThrows(InputError::class.java) { run(mapOf("sheet" to "Gate A, 12.5")) }
        assertTrue(e.message!!.contains("whole number"))
        assertThrows(InputError::class.java) { run(mapOf("sheet" to "Gate A, -3")) }
        val noCount = assertThrows(InputError::class.java) { run(mapOf("sheet" to "Gate A")) }
        assertTrue(noCount.message!!.startsWith("Line 1"))
        assertThrows(InputError::class.java) { run(mapOf("target" to "lots")) }
        assertThrows(InputError::class.java) { run(mapOf("target" to "400.5")) }
        assertThrows(InputError::class.java) { run(mapOf("price" to "-5")) }
    }
}
