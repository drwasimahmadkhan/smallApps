package com.smallapps.customerlist

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test

class LogicTest {
    private val s = buildSpec()
    private val d = s.defaults() + ("today" to "2026-12-16")

    @Test fun defaults() {
        // Days since last contact on 16 Dec: Shahid 2 Sep = 28 + 31 + 30 + 16 = 105; Farah 28 Oct = 3 + 30 + 16 = 49; Bilal 15 Nov = 31; Aslam 6; Noreen 2.
        val o = s.compute(d)
        assertEquals("3: Shahid Pervaiz (105 days), Mrs. Farah Naz (49 days), Bilal Electronics (31 days)", o.items[0].second)
        assertEquals("All 5 customers", o.items[1].second)
        assertEquals("Saddar 2, Gulberg 1, Hall Road 1, Model Town 1", o.items[2].second)
        assertEquals("None", o.items[3].second)
        assertEquals(listOf("Bilal Electronics", "Haji Aslam", "Mrs. Farah Naz", "Noreen", "Shahid Pervaiz"), o.rows.map { it[0] })
        assertEquals(listOf("Bilal Electronics", "042-35761234", "Hall Road", "2026-11-15", "31", "pays by cheque, 30 days credit"), o.rows[0])
        assertEquals("0321-7654321", o.rows[2][1])
        assertEquals(listOf("Shahid Pervaiz", "0333-5558899", "Saddar", "2026-09-02", "105", "—"), o.rows[4])
    }

    @Test fun search() {
        val o = s.compute(d + ("search" to "saddar"))
        assertEquals("2 of 5 match \"saddar\"", o.items[1].second); assertEquals(listOf("Haji Aslam", "Shahid Pervaiz"), o.rows.map { it[0] })
        assertEquals(listOf("Haji Aslam"), s.compute(d + ("search" to "Rice SADDAR")).rows.map { it[0] })
        assertEquals(listOf("Noreen"), s.compute(d + ("search" to "1239876")).rows.map { it[0] })
        assertEquals(listOf("Mrs. Farah Naz"), s.compute(d + ("search" to "03217654321")).rows.map { it[0] })
        assertEquals(0, s.compute(d + ("search" to "karachi")).rows.size)
    }

    @Test fun phones() {
        assertEquals("0321-7654321" to "03217654321", phone("0092 321 7654321", "x"))
        assertEquals("0300-1234567" to "03001234567", phone("3001234567", "x"))
        assertEquals("(051) 2345678" to "0512345678", phone("(051) 2345678", "x"))
        assertEquals("—" to "", phone("", "x"))
    }

    @Test fun duplicatesAndNever() {
        val o = s.compute(d + ("customers" to s.defaults()["customers"] + "\nAslam Bhai, +923001234567, , ,"))
        assertEquals("0300-1234567: Haji Aslam and Aslam Bhai", o.items[3].second)
        assertEquals(true, o.items[0].second.startsWith("4: Aslam Bhai (never contacted), Shahid Pervaiz (105 days)"))
        assertEquals("Saddar 2, Gulberg 1, Hall Road 1, Model Town 1, No area 1", o.items[2].second)
    }

    @Test fun notesKeepTheirAmountsAndPlus92Mobiles() {
        // The note is everything after the 4th comma, exactly as typed: "owes Rs 8,400, pays Friday" (it was "owes Rs 8, 400, pays Friday").
        val today = java.time.LocalDate.parse("2026-12-16")
        val c = parseCustomers("Kashif Traders, 92 300 1234567, Anarkali, 2026-12-01, owes Rs 8,400, pays Friday", today)[0]
        assertEquals("owes Rs 8,400, pays Friday", c.note)
        // 92 300 1234567 is the same mobile as 0300-1234567, so it is shown that way and found as a duplicate of Haji Aslam.
        assertEquals("0300-1234567", c.phone)
        val o = s.compute(d + ("customers" to s.defaults()["customers"] + "\nKashif Traders, 92 300 1234567, Anarkali, 2026-12-01, owes Rs 8,400"))
        assertEquals("0300-1234567: Haji Aslam and Kashif Traders", o.items[3].second)
        assertEquals(listOf("Kashif Traders", "0300-1234567", "Anarkali", "2026-12-01", "15", "owes Rs 8,400"), o.rows[2]) // sorted by name: Bilal, Haji, Kashif
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { s.compute(d + ("customers" to "Ali, 0300-1234567")) }
        assertThrows(InputError::class.java) { s.compute(d + ("customers" to "Ali, 0300-12345ab, Saddar, 2026-12-01")) }
        assertThrows(InputError::class.java) { s.compute(d + ("customers" to "Ali, 12345, Saddar, 2026-12-01")) }
        assertThrows(InputError::class.java) { s.compute(d + ("customers" to "Ali, 0300-1234567, Saddar, 2026-12-31")) }
        assertThrows(InputError::class.java) { s.compute(d + ("customers" to "Ali, 0300-1234567, Saddar, 01-12-2026")) }
        val e = assertThrows(InputError::class.java) { s.compute(d + ("days" to "0")) }
        assertEquals("Follow-up days must be at least 1.", e.message)
        assertThrows(InputError::class.java) { s.compute(d + ("customers" to "")) }
    }
}
