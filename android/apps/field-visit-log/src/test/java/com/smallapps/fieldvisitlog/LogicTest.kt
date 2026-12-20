package com.smallapps.fieldvisitlog

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test
import java.time.LocalDate

class LogicTest {
    private val s = buildSpec()
    private val d = s.defaults() + mapOf("today" to "2026-12-16", "from" to "2026-12-01", "to" to "2026-12-16")
    private val today = LocalDate.of(2026, 12, 16)

    @Test fun december() {
        // 1-16 Dec: Medicare (1st, 15th), Al-Shifa (3rd), City Hospital (8th) = 4 visits, 3 clients. Orders 45,000 + 120,000 = 165,000 on 2 of 4 visits.
        // 12 + 18 + 25 + 12 = 67 km x 15 = 1,005. Hamza last seen 20 Oct = 11 + 30 + 16 = 57 days; Fazal 10 Nov = 20 + 16 = 36 days.
        val o = s.compute(d)
        assertEquals("Visits from 1 Dec 2026 to 16 Dec 2026", o.items[0].first); assertEquals("4 visits to 3 clients", o.items[0].second)
        assertEquals("165,000 from 2 of 4 visits (50%)", o.items[1].second)
        assertEquals("67 km", o.items[2].second); assertEquals("Travel claim at 15 per km", o.items[3].first); assertEquals("1,005", o.items[3].second)
        assertEquals("Hamza Chemist (57 days), Fazal Medical (36 days)", o.items[4].second)
        assertEquals("Al-Shifa Clinic 2026-12-17, Medicare Pharmacy 2026-12-22", o.items[5].second)
        assertEquals(listOf("Hamza Chemist", "Fazal Medical", "Al-Shifa Clinic", "City Hospital store", "Medicare Pharmacy"), o.rows.map { it[0] })
        assertEquals(listOf("Hamza Chemist", "Malir", "2026-10-20", "57", "0", "0", "slow payer"), o.rows[0])
        assertEquals(listOf("Fazal Medical", "Korangi", "2026-11-10", "36", "0", "0", "—"), o.rows[1])
        assertEquals("doctor on leave, come back", o.rows[2][6])
        assertEquals(listOf("Medicare Pharmacy", "Saddar", "2026-12-15", "1", "2", "45,000", "wants the new price list"), o.rows[4])
    }

    @Test fun missedFollowUp() {
        val o = s.compute(d + mapOf("today" to "2026-12-20", "to" to "2026-12-20"))
        assertEquals("Al-Shifa Clinic (missed, was 2026-12-17), Medicare Pharmacy 2026-12-22", o.items[5].second)
    }

    @Test fun emptyPeriod() {
        val o = s.compute(d + mapOf("from" to "2026-01-01", "to" to "2026-01-31"))
        assertEquals("0 visits to 0 clients", o.items[0].second); assertEquals("0", o.items[1].second); assertEquals("0 km", o.items[2].second)
        assertEquals("0", o.rows[4][4])
    }

    @Test fun parsing() {
        val v = parseVisits("2026-12-01, medicare pharmacy, Saddar, 12.5, 0, , \n2026-12-02, Medicare Pharmacy, Saddar, 3, 100, note only", today)
        assertEquals("medicare pharmacy", v[1].client); assertEquals(12.5, v[0].km, 0.0); assertEquals("note only", v[1].note); assertEquals(null, v[1].next)
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { parseVisits("2026-12-01, Medicare, Saddar, 12", today) }
        assertThrows(InputError::class.java) { parseVisits("2026-12-20, Medicare, Saddar, 12, 0", today) }
        assertThrows(InputError::class.java) { parseVisits("2026-12-01, Medicare, Saddar, -3, 0", today) }
        assertThrows(InputError::class.java) { parseVisits("2026-12-01, Medicare, Saddar, 12, 0, 2026-11-30", today) }
        assertThrows(InputError::class.java) { parseVisits("2026-12-01, Medicare, Saddar, twelve, 0", today) }
        val e = assertThrows(InputError::class.java) { s.compute(d + ("from" to "2026-12-20")) }
        assertEquals("The report end is before its start.", e.message)
        assertThrows(InputError::class.java) { s.compute(d + ("visits" to "")) }
        assertThrows(InputError::class.java) { s.compute(d + ("rate" to "abc")) }
    }

    @Test fun groupedOrderIsRead() {
        val v = parseVisits("2026-12-03, Al-Shifa Clinic, Gulshan, 18, 1,25,000, 2026-12-17, call back", today)[0]
        assertEquals(18.0, v.km, 0.0); assertEquals(125000.0, v.order, 0.0); assertEquals("call back", v.note)
    }
}
