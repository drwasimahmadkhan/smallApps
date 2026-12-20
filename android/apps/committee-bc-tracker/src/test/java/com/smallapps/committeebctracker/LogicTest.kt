package com.smallapps.committeebctracker

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("now" to "2026-12") + m) }

    @Test fun now() {
        // 6 members x 10,000 = 60,000 pot. Oct, Nov, Dec: December is the 3rd month, which is "You"; paid 3 x 10,000.
        // Ayesha, Bilal, You and Sana paid this month = 40,000; Fatima and Hamza still owe 20,000.
        val o = run()
        assertEquals("60,000", o.items[0].second); assertEquals("You", o.items[1].second); assertEquals("Your turn" to "2026-12", o.items[2])
        assertEquals("30,000 of 60,000", o.items[3].second); assertEquals("Receiving this month", o.items[4].second)
        assertEquals("40,000 of 60,000", o.items[5].second); assertEquals("Fatima, Hamza (20,000)", o.items[6].second)
        assertEquals("2026-12 ←", o.rows[2][0]); assertEquals(6, o.rows.size)
    }

    @Test fun beforeAndAfter() {
        val after = run(mapOf("now" to "2027-06"))
        assertEquals("Committee finished", after.items[1].second); assertEquals("Received", after.items[4].second); assertEquals(5, after.items.size)
        val before = run(mapOf("now" to "2026-09"))
        assertEquals("Not started (starts 2026-10)", before.items[1].second); assertEquals("0 of 60,000", before.items[3].second)
        assertEquals("in 3 months (2026-12)", before.items[4].second)
        assertEquals("in 1 month (2026-12)", run(mapOf("now" to "2026-11")).items[4].second)
        // Across a year end: start 2026-10, now 2027-01 is the 4th month -> Fatima.
        assertEquals("Fatima", run(mapOf("now" to "2027-01")).items[1].second)
    }

    @Test fun twoShares() {
        // You hold shares 2 and 4 of 4 at 5,000: pot 20,000. In March (3rd month) you have paid 3 x 5,000 x 2 = 30,000 of 40,000,
        // received the February pot and get the next in April.
        val o = run(mapOf("members" to "Ali\nYou\nBano\nyou", "amount" to "5000", "start" to "2026-01", "now" to "2026-03", "paid" to "Ali\nBano"))
        assertEquals("Your turns (2 shares)" to "2026-02, 2026-04", o.items[2]); assertEquals("30,000 of 40,000", o.items[3].second)
        assertEquals("Received 1 of 2; next in 1 month (2026-04)", o.items[4].second)
        assertEquals("10,000 of 20,000", o.items[5].second); assertEquals("You (10,000)", o.items[6].second)
    }

    @Test fun notInListAndAllPaid() {
        assertEquals("Name not in list", run(mapOf("me" to "Zara")).items[2].second)
        assertEquals("Everyone has paid", run(mapOf("paid" to "Ayesha\nBilal\nYou\nFatima\nHamza\nSana")).items[6].second)
        assertEquals(5, run(mapOf("paid" to "")).items.size)
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { run(mapOf("members" to "Ali")) }
        assertThrows(InputError::class.java) { run(mapOf("start" to "2026-13")) }
        assertThrows(InputError::class.java) { run(mapOf("start" to "0026-10")) }
        assertThrows(InputError::class.java) { run(mapOf("amount" to "0")) }
        assertThrows(InputError::class.java) { run(mapOf("amount" to "ten")) }
        val e = assertThrows(InputError::class.java) { run(mapOf("paid" to "Ayesha\nZara")) }
        assertTrue(e.message!!.contains("Zara") && e.message!!.contains("line 2"))
    }
}
