package com.smallapps.hotelbookingnotes

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.LocalDate

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("today" to "2026-12-16") + m) }

    @Test fun defaults() {
        // Nights: PC 24-26 = 2, Shangrila 27-30 = 3, Hotel One 30 Dec-1 Jan = 2, Marriott (past) 2 -> 9, 7 ahead.
        // Left to pay: PC 42,000 - 10,000 = 32,000 and Hotel One 18,000 = 50,000. Totals 191,000, paid 141,000.
        val o = run()
        assertEquals("Pearl Continental, Lahore on 2026-12-24 (in 8 days), ref PC-88231", o.items[0].second)
        assertEquals("Not in a hotel today", o.items[1].second)
        assertEquals("9 in 4 bookings (7 still ahead)", o.items[2].second)
        assertEquals("Rs 50,000 (Pearl Continental 32,000, Hotel One 18,000)", o.items[3].second)
        assertEquals("Rs 191,000, paid Rs 141,000", o.items[4].second)
        assertEquals("Pearl Continental on 2026-12-18 (in 2 days)", o.items[5].second)
        assertEquals("None", o.items[6].second)
        assertEquals("1 night from 2026-12-26 between Pearl Continental and Shangrila Resort", o.items[7].second)
        assertEquals(listOf("Pearl Continental", "Lahore", "2026-12-24", "2", "PC-88231", "32,000", "—"), o.rows[0])
        assertEquals(3, o.rows.size)
        assertEquals("lake-view room", o.rows[1][6])
    }

    @Test fun staying() {
        // On 28 Dec you are at Shangrila; next check-in is Hotel One on 30 Dec. PC's cancel date has passed.
        val o = run(mapOf("today" to "2026-12-28", "past" to "true"))
        assertEquals("Shangrila Resort until 2026-12-30, ref SR4471", o.items[1].second)
        assertEquals("Hotel One, Islamabad on 2026-12-30 (in 2 days), ref H1-90412", o.items[0].second)
        assertEquals("Hotel One on 2026-12-28 (today)", o.items[5].second)
        assertEquals(4, o.rows.size); assertEquals("Marriott", o.rows[0][0])
    }

    @Test fun clashAndParsing() {
        val b = parseBookings("A, Murree, 2027-01-05, 2027-01-08, X1, 30000, Paid: 5000, Free cancellation until 2027-01-01\nB, Murree, 2027-01-07, 2027-01-09, X2, 20000")
        assertEquals(5000.0, b[0].paid, 0.0); assertEquals(LocalDate.parse("2027-01-01"), b[0].cancelBy)
        val c = clashes(b)
        assertEquals(1, c.size); assertEquals("A" to "B", c[0].first.hotel to c[0].second.hotel)
        // Back-to-back stays (check-out day = next check-in) are not a clash and leave no gap.
        val t = parseBookings("A, X, 2027-01-05, 2027-01-08, 1, 0\nB, X, 2027-01-08, 2027-01-09, 2, 0")
        assertTrue(clashes(t).isEmpty()); assertTrue(gaps(t).isEmpty())
    }

    @Test fun badInput() {
        val e = assertThrows(InputError::class.java) { parseBookings("A, Lahore, 2026-12-24, 2026-12-24, X, 1000") }
        assertTrue(e.message!!.contains("check-out must be after check-in"))
        assertThrows(InputError::class.java) { parseBookings("A, Lahore, 2026-12-24, 2026-12-26, X") }
        assertThrows(InputError::class.java) { parseBookings("A, Lahore, 2026-12-24, 2026-12-26, X, 1000, paid 2000") }
        assertThrows(InputError::class.java) { parseBookings("A, Lahore, 2026-12-24, 2026-12-26, X, Rs. 1000") }
        assertThrows(InputError::class.java) { parseBookings("A, Lahore, 2026-02-30, 2026-03-02, X, 1000") }
        assertThrows(InputError::class.java) { parseBookings("A, Lahore, 2026-12-24, 2026-12-26, X, 1000, cancel by soon") }
        assertThrows(InputError::class.java) { run(mapOf("list" to "")) }
    }

    @Test fun groupedPricesAreRead() {
        val b = parseBookings("PC, Lahore, 2026-12-24, 2026-12-26, PC-88231, 42,000, paid 10,000, breakfast included")[0]
        assertEquals(42000.0, b.price, 0.0); assertEquals(10000.0, b.paid, 0.0); assertEquals("breakfast included", b.notes)
    }
}
