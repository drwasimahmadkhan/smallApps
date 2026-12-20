package com.smallapps.servicejobtracker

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
        // Open: Imran, Sadia, Waqas, Nasir, Khalid. Ready: Imran (since promised 12 Dec, 4 days) 6,500-2,000 = 4,500 and Nasir (since 4 Dec, 12 days) 2,500.
        // Sadia was promised 15 Dec: 1 day late. To collect 4,500 + 4,500 + 5,000 + 2,500 = 16,500; advances 2,000 + 3,000 + 1,000 = 6,000.
        // Amna: received 8 Dec, delivered 9 Dec = 1 day.
        val o = s.compute(d)
        assertEquals("5", o.items[0].second)
        assertEquals("2 (Imran, Nasir), collect 7,000", o.items[1].second)
        assertEquals("Sadia (1 day)", o.items[2].second)
        assertEquals("Nasir (12 days)", o.items[3].second)
        assertEquals("16,500", o.items[4].second); assertEquals("6,000", o.items[5].second); assertEquals("Khalid", o.items[6].second)
        assertEquals("1 (from 1 job)", o.items[7].second)
        assertEquals(listOf("Nasir", "Imran", "Sadia", "Waqas", "Khalid", "Amna"), o.rows.map { it[0] })
        assertEquals(listOf("Nasir", "LED TV 32 inch no display", "Ready, waiting 12 days", "2026-12-05", "15", "2,500"), o.rows[0])
        assertEquals(listOf("Repairing, 1 day late", "5", "4,500"), listOf(o.rows[2][2], o.rows[2][4], o.rows[2][5]))
        assertEquals(listOf("Waiting parts", "2", "5,000"), listOf(o.rows[3][2], o.rows[3][4], o.rows[3][5]))
        assertEquals(listOf("Received", "Not priced"), listOf(o.rows[4][2], o.rows[4][5]))
        assertEquals(listOf("Amna", "Oppo charging port", "Delivered 2026-12-09", "2026-12-09", "1", "—"), o.rows[5])
    }

    @Test fun nothingOpen() {
        // Delivered 3 and 5 days after receiving: average 4.
        val o = s.compute(d + ("jobs" to "Ali, Fan, 2026-12-01, 2026-12-03, 800, 0, delivered 2026-12-04\nBina, Iron, 2026-12-02, 2026-12-04, 600, 600, delivered 2026-12-07\nCh, Radio, 2026-12-02, 2026-12-04, 0, 0, cancelled"))
        assertEquals("0", o.items[0].second); assertEquals("None", o.items[1].second); assertEquals("None", o.items[2].second)
        assertEquals("0", o.items[4].second); assertEquals("4 (from 2 jobs)", o.items[7].second)
        assertEquals(listOf("Cancelled", "—", "—"), listOf(o.rows[2][2], o.rows[2][4], o.rows[2][5]))
    }

    @Test fun parsing() {
        val j = parseJobs("Ali, Fan, 2026-12-10, 2026-12-16, 800, 0, Waiting for parts", today)[0]
        assertEquals("waiting parts", j.status); assertEquals(800.0, j.balance, 0.0)
        assertEquals("Repairing, due today", s.compute(d + ("jobs" to "Ali, Fan, 2026-12-10, 2026-12-16, 800, 0, repairing")).rows[0][2])
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { parseJobs("Ali, Fan, 2026-12-10, 2026-12-12, 800, 0", today) }
        assertThrows(InputError::class.java) { parseJobs("Ali, Fan, 2026-12-10, 2026-12-08, 800, 0, received", today) }
        assertThrows(InputError::class.java) { parseJobs("Ali, Fan, 2026-12-10, 2026-12-12, 800, 900, received", today) }
        assertThrows(InputError::class.java) { parseJobs("Ali, Fan, 2026-12-10, 2026-12-12, 800, 0, fixed", today) }
        assertThrows(InputError::class.java) { parseJobs("Ali, Fan, 2026-12-10, 2026-12-12, 800, 0, repairing 2026-12-11", today) }
        assertThrows(InputError::class.java) { parseJobs("Ali, Fan, 2026-12-10, 2026-12-12, 800, 0, ready 2026-12-20", today) }
        assertThrows(InputError::class.java) { parseJobs("Ali, Fan, 2026-12-18, 2026-12-20, 800, 0, received", today) }
        val e = assertThrows(InputError::class.java) { parseJobs("Ali, Fan, 2026-12-10, 2026-12-12, eight hundred, 0, received", today) }
        assertEquals("Enter a valid number for Charge on job line 1.", e.message)
        assertThrows(InputError::class.java) { s.compute(d + ("pickup" to "0")) }
    }

    @Test fun groupedAmountsAreRead() {
        val j = parseJobs("Imran, A52 screen, 2026-12-10, 2026-12-12, 6,500, 2,000, repairing", LocalDate.of(2026, 12, 16))[0]
        assertEquals(6500.0, j.charge, 0.0); assertEquals(2000.0, j.advance, 0.0); assertEquals("repairing", j.status)
    }
}
