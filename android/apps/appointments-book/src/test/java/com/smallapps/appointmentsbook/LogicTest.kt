package com.smallapps.appointmentsbook

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test

class LogicTest {
    private val s = buildSpec()
    private val d = s.defaults() + ("day" to "2026-12-16")

    @Test fun defaults() {
        // 16 Dec: Sara 10:00-10:45 and Hina 10:30-11:30 overlap 10:30-10:45. Busy 10:00-11:30 (90) + 12:00-13:30 (90) + 15:00-15:30 (30) + 16:00-18:00 (120)
        // = 330 min = 5 h 30 min of 10 h. Free: 11:30-12:00, 13:30-15:00, 15:30-16:00, 18:00-20:00 (all 30 min or more).
        val o = s.compute(d)
        assertEquals("Bookings on Wednesday, 16 December 2026", o.items[0].first); assertEquals("5", o.items[0].second)
        assertEquals("10:30–10:45 (Sara, Hina)", o.items[1].second)
        assertEquals("5 h 30 min of 10 h", o.items[2].second)
        assertEquals("11:30–12:00, 13:30–15:00, 15:30–16:00, 18:00–20:00", o.items[3].second)
        assertEquals("None", o.items[4].second); assertEquals("1: Zoya", o.items[5].second)
        assertEquals("2026-12-17 11:00, Sana (Hair colour); 1 in all", o.items[6].second)
        assertEquals(listOf("10:00", "10:45", "Sara", "Haircut", "Double booked"), o.rows[0])
        assertEquals(listOf("Double booked", "Booked", "No-show", "Booked"), o.rows.drop(1).map { it[4] })
        assertEquals(listOf("16:00", "18:00", "Rabia", "Mehndi", "Booked"), o.rows[4])
    }

    @Test fun twoChairs() {
        // Two at once is fine, so only 10:30-10:45 has both chairs busy.
        val o = s.compute(d + ("chairs" to "2"))
        assertEquals("None", o.items[1].second); assertEquals("10:00–10:30, 10:45–20:00", o.items[3].second)
    }

    @Test fun cancelledFreesTime() {
        // Hina cancelled: Sara ends 10:45, next is 12:00, a 75-minute gap. A 60-minute minimum drops the 30-minute gaps.
        val list = s.defaults()["bookings"]!!.replace("Hina, Facial", "Hina, Facial, cancelled")
        val o = s.compute(d + mapOf("bookings" to list, "gap" to "60"))
        assertEquals("4 (1 cancelled)", o.items[0].second); assertEquals("None", o.items[1].second)
        assertEquals("10:45–12:00, 13:30–15:00, 18:00–20:00", o.items[3].second)
        assertEquals("4 h 45 min of 10 h", o.items[2].second)
    }

    @Test fun outsideHoursAndEmptyDay() {
        val o = s.compute(d + mapOf("bookings" to "2026-12-16, 19:30, 60, Late, Wax", "hours" to "10:00 - 20:00"))
        assertEquals("Late", o.items[4].second); assertEquals("Outside hours", o.rows[0][4]); assertEquals("10:00–19:30", o.items[3].second)
        val e = s.compute(d + ("day" to "2026-12-20"))
        assertEquals("0", e.items[0].second); assertEquals("10:00–20:00", e.items[3].second); assertEquals("0 min of 10 h", e.items[2].second)
    }

    @Test fun spellingsAndServiceCommas() {
        // "canceled" and "No show" are read as cancelled and no-show; hours may be written with "to".
        val b = parseBookings("2026-12-16, 11:00, 30, Nida, Wax, canceled\n2026-12-16, 11:30, 30, Iqra, Wax, No show")
        assertEquals(listOf("cancelled", "no-show"), b.map { it.status })
        // Nida cancelled, so only Iqra 11:30-12:00 is busy in 09:00-13:00: free 09:00-11:30 and 12:00-13:00, busy 30 min of 4 h.
        val o = s.compute(d + mapOf("bookings" to "2026-12-16, 11:00, 30, Nida, Wax, canceled\n2026-12-16, 11:30, 30, Iqra, Wax, No show", "hours" to "09:00 to 13:00"))
        assertEquals("09:00–11:30, 12:00–13:00", o.items[3].second); assertEquals("30 min of 4 h", o.items[2].second)
        // A service written with a comma gives six fields, and its second part is not a status, so the line is refused.
        val e = assertThrows(InputError::class.java) { parseBookings("2026-12-16, 10:00, 45, Sara, Cut, wash") }
        assertEquals("Line 1: at the end write only done, cancelled or no-show.", e.message)
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { parseBookings("2026-12-16, 10:00, 45, Sara") }
        assertThrows(InputError::class.java) { parseBookings("2026-12-16, 25:00, 45, Sara, Cut") }
        assertThrows(InputError::class.java) { parseBookings("2026-12-16, 10am, 45, Sara, Cut") }
        assertThrows(InputError::class.java) { parseBookings("2026-12-16, 23:30, 60, Sara, Cut") }
        assertThrows(InputError::class.java) { parseBookings("2026-12-16, 10:00, 0, Sara, Cut") }
        assertThrows(InputError::class.java) { parseBookings("2026-12-16, 10:00, 45, Sara, Cut, late") }
        val e = assertThrows(InputError::class.java) { s.compute(d + ("hours" to "20:00-10:00")) }
        assertEquals("Open hours: the closing time must be after the opening time.", e.message)
        assertThrows(InputError::class.java) { s.compute(d + ("chairs" to "0")) }
    }
}
