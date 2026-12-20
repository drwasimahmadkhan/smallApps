package com.smallapps.schoolfeetracker

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + m) }
    @Test fun defaults() {
        // 6 months so far: Ali owes 1 x 12,500, Fatima 0, Hassan 2 x 7,500 -> 27,500. Monthly 12,500 + 9,800 + 7,500 = 29,800.
        // Year: 29,800 x 12 + 3 x 8,000 = 381,600. Paid: 62,500 + 58,800 + 30,000 = 151,300; left: 87,500 + 58,800 + 60,000 = 206,300.
        val o = run()
        assertEquals("27,500", o.items[0].second); assertEquals("29,800", o.items[1].second); assertEquals("381,600", o.items[2].second)
        assertEquals("151,300", o.items[3].second); assertEquals("206,300", o.items[4].second); assertEquals("No one", o.items[5].second)
        assertEquals(listOf("Hassan", "Month 4", "2", "15,000"), o.rows[2])
    }
    @Test fun ahead() { val o = run(mapOf("months" to "3")); assertEquals("0", o.items[0].second); assertEquals("Ali (2 months), Fatima (3 months), Hassan (1 month)", o.items[5].second) }
    @Test fun nothingPaid() {
        // Nobody has paid: 6 months x 29,800 = 178,800 due now, and the whole year 12 x 29,800 = 357,600 is left.
        val o = run(mapOf("kids" to "Ali, 12500, 0\nFatima, 9800, 0\nHassan, 7500, 0"))
        assertEquals("178,800", o.items[0].second); assertEquals("357,600", o.items[4].second)
        assertEquals(listOf("Ali", "Nothing yet", "6", "75,000"), o.rows[0])
    }
    @Test fun bad() {
        assertThrows(InputError::class.java) { run(mapOf("kids" to "Ali, 100")) }
        assertThrows(InputError::class.java) { run(mapOf("kids" to "")) }
        assertThrows(InputError::class.java) { run(mapOf("months" to "13")) }
        assertThrows(InputError::class.java) { run(mapOf("kids" to "Ali, -5, 2")) }
        // 14 months paid in a 12-month year used to be accepted and silently capped.
        assertEquals("Ali has 14 months paid, more than the 12 months in the school year.", assertThrows(InputError::class.java) { run(mapOf("kids" to "Ali, 100, 14")) }.message)
        assertThrows(InputError::class.java) { run(mapOf("kids" to "Ali, 12,50, 5")) }   // badly grouped fee
    }

    @Test fun groupedFeesAreRead() {
        // The same children as the defaults with the fees written 12,500 / 9,800 / 7,500 give the same totals.
        val o = run(mapOf("kids" to "Ali, 12,500, 5\nFatima, 9,800, 6\nHassan, 7,500, 4", "annual" to "8,000"))
        assertEquals("27,500", o.items[0].second); assertEquals("29,800", o.items[1].second); assertEquals("381,600", o.items[2].second)
        assertEquals(run().items, o.items); assertEquals(run().rows, o.rows)
    }
}
