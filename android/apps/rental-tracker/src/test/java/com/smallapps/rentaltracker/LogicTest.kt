package com.smallapps.rentaltracker

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test
import java.time.LocalDate

class LogicTest {
    private val s = buildSpec()
    private val d = s.defaults() + ("today" to "2026-12-16")
    private val today = LocalDate.of(2026, 12, 16)

    @Test fun defaults() {
        // Chairs 100x15x2 days = 3,000 less 3,000 deposit = 0. Shamiana 2,500 x 3 days = 7,500 (back 1 day late).
        // Generator 3,000 x 3 days (13-16 Dec) = 9,000 - 5,000 = 4,000, 1 day late. Tables 20x50x1 = 1,000 - 1,000 = 0.
        // Crockery 2x800x6 days = 9,600, 4 days late. Sound system 4,000, paid.
        // Akram 4,000 + 9,600 = 13,600; Rizwan 7,500. Rent 3,000 + 7,500 + 9,000 + 1,000 + 9,600 + 4,000 = 34,100.
        val o = s.compute(d)
        assertEquals("3: Generator 5 kVA, Tables, Crockery set", o.items[0].second)
        assertEquals("Crockery set, Akram (4 days), Generator 5 kVA, Akram (1 day)", o.items[1].second)
        assertEquals("None", o.items[2].second)
        assertEquals("21,100 (Akram 13,600, Rizwan 7,500)", o.items[3].second)
        assertEquals("0", o.items[4].second); assertEquals("6,000", o.items[5].second); assertEquals("34,100", o.items[6].second)
        assertEquals(listOf("Crockery set", "Generator 5 kVA", "Tables", "Sound system", "Chairs", "Shamiana 20x40"), o.rows.map { it[0] })
        assertEquals(listOf("Crockery set", "Akram", "2", "2026-12-10", "2026-12-12", "6", "9,600", "Collect 9,600", "Out, 4 days late"), o.rows[0])
        assertEquals(listOf("1", "1,000", "Square", "Out, due in 2 days"), o.rows[2].subList(5, 9))
        assertEquals(listOf("1", "4,000", "Settled", "Closed"), o.rows[3].subList(5, 9))
        assertEquals(listOf("2", "3,000", "Square", "Returned"), o.rows[4].subList(5, 9))
        assertEquals(listOf("3", "7,500", "Collect 7,500", "Returned 1 day late"), o.rows[5].subList(5, 9))
    }

    @Test fun lateFine() {
        // Fine 200 per item per late day: Shamiana +200, Generator +200, Crockery 2 x 4 x 200 = +1,600.
        val o = s.compute(d + ("fine" to "200"))
        assertEquals("23,100 (Akram 15,400, Rizwan 7,700)", o.items[3].second)
    }

    @Test fun refundAndSameDay() {
        val o = s.compute(d + ("rentals" to "Camera, Ali, 1, 1500, 2026-12-14, 2026-12-15, 5000, 2026-12-15\nDrill, Ali, 1, 300, 2026-12-16, 2026-12-16, 0"))
        assertEquals("3,500", o.items[4].second); assertEquals("Drill, Ali", o.items[2].second)
        assertEquals(listOf("1", "300", "Collect 300", "Out, due today"), o.rows[0].subList(5, 9))
        assertEquals("Give back 3,500", o.rows[1][7])
        // Still out with a deposit bigger than the rent so far: nothing to give back yet.
        assertEquals("Deposit covers it", s.compute(d + ("rentals" to "Camera, Ali, 1, 1500, 2026-12-15, 2026-12-18, 5000")).rows[0][7])
        val r = parseRentals("Camera, Ali, 1, 1500, 2026-12-14, 2026-12-15, 5000, paid, 2026-12-15", today)[0]
        assertEquals(true, r.paid); assertEquals(LocalDate.of(2026, 12, 15), r.returned)
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { parseRentals("Chairs, Rizwan, 100, 15, 2026-12-12, 2026-12-14", today) }
        assertThrows(InputError::class.java) { parseRentals("Chairs, Rizwan, 100, 15, 2026-12-12, 2026-12-10, 0", today) }
        assertThrows(InputError::class.java) { parseRentals("Chairs, Rizwan, 100, 15, 2026-12-20, 2026-12-22, 0", today) }
        assertThrows(InputError::class.java) { parseRentals("Chairs, Rizwan, 100, 15, 2026-12-12, 2026-12-14, 0, 2026-12-11", today) }
        assertThrows(InputError::class.java) { parseRentals("Chairs, Rizwan, 100, 15, 2026-12-12, 2026-12-14, 0, returned", today) }
        assertThrows(InputError::class.java) { parseRentals("Chairs, Rizwan, 0, 15, 2026-12-12, 2026-12-14, 0", today) }
        val e = assertThrows(InputError::class.java) { parseRentals("Chairs, Rizwan, 100, free, 2026-12-12, 2026-12-14, 0", today) }
        assertEquals("Enter a valid number for Rent per day on line 1.", e.message)
        assertThrows(InputError::class.java) { s.compute(d + ("fine" to "-5")) }
    }

    @Test fun groupedNumbersAreRead() {
        val r = parseRentals("Chairs, Rizwan, 1,000, 15, 2026-12-12, 2026-12-14, 13,000", LocalDate.of(2026, 12, 16))[0]
        assertEquals(1000, r.qty); assertEquals(15.0, r.rate, 0.0); assertEquals(13000.0, r.deposit, 0.0)
    }
}
