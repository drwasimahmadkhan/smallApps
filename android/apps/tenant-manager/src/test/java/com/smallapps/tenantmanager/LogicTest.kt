package com.smallapps.tenantmanager

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test
import java.time.LocalDate

class LogicTest {
    private val s = buildSpec()
    private val d = s.defaults() + ("today" to "2026-12-16")
    @Test fun defaults() {
        // Asif: Jun (move-in) + 5 Jul..5 Dec = 7 months x 35,000 = 245,000 - 210,000 paid = 35,000 due.
        // Nadia: 10 Sep + Oct, Nov, Dec = 4 x 28,000 = 112,000, all paid. Bilal: Dec 2025 to Nov 2026 (agreement ended 30 Nov) = 12 x 50,000 = 600,000, all paid.
        val o = s.compute(d)
        assertEquals("35,000", o.items[0].second); assertEquals("1 of 3", o.items[1].second)
        assertEquals("328,000", o.items[2].second); assertEquals("113,000", o.items[3].second)
        assertEquals("276,000", o.items[5].second); assertEquals("Nadia (46 days), Bilal Traders (expired)", o.items[6].second)
        assertEquals(listOf("Flat 1", "Asif Khan", "35,000", "7", "210,000", "35,000 due", "Till 2027-05-31"), o.rows[0])
        assertEquals("Ends in 46 days", o.rows[1][6]); assertEquals("12", o.rows[2][3]); assertEquals("Expired 16 days ago, renew it", o.rows[2][6])
    }
    @Test fun monthsCounting() {
        val t = Tenant("A", "Ali", 1000.0, 0.0, LocalDate.of(2026, 10, 20), null)
        // Move-in 20 Oct counts; 5 Nov counts; 5 Dec counts on the 5th but not on the 4th.
        assertEquals(3, monthsDue(t, 5, LocalDate.of(2026, 12, 5))); assertEquals(2, monthsDue(t, 5, LocalDate.of(2026, 12, 4)))
        assertEquals(0, monthsDue(t, 5, LocalDate.of(2026, 10, 19)))
    }
    @Test fun advance() {
        val o = s.compute(mapOf("tenants" to "Room, Ali, 10000, 0, 2026-12-01", "payments" to "2026-12-01, ali, 30000", "dueDay" to "1", "today" to "2026-12-16"))
        assertEquals("0", o.items[0].second); assertEquals("20,000", o.items[4].second); assertEquals("20,000 advance", o.rows[0][5]); assertEquals("No end date", o.rows[0][6])
    }
    @Test fun bad() {
        assertThrows(InputError::class.java) { parseTenants("Flat 1, Asif, 35000") }
        assertThrows(InputError::class.java) { parseTenants("Flat 1, Asif, 0, 0, 2026-01-01") }
        assertThrows(InputError::class.java) { parseTenants("A, Asif, 100, 0, 2026-01-01\nB, asif, 100, 0, 2026-01-01") }
        assertThrows(InputError::class.java) { parseTenants("A, Asif, 100, 0, 2026-05-01, 2026-01-01") }
        assertThrows(InputError::class.java) { s.compute(d + ("payments" to "2026-12-01, Stranger, 500")) }
        assertThrows(InputError::class.java) { s.compute(d + ("tenants" to "A, Old, 100, 0, 1960-01-01")) }
        val e = assertThrows(InputError::class.java) { s.compute(d + ("dueDay" to "31")) }
        assertEquals("Due day must be at most 28.", e.message)
    }

    @Test fun groupedAmountsAreRead() {
        val t = parseTenants("Flat 1, Asif Khan, 35,000, 70,000, 2026-06-01, 2027-05-31")[0]
        assertEquals(35000.0, t.rent, 0.0); assertEquals(70000.0, t.deposit, 0.0)
        // The default payments written with grouping commas give the same result as without.
        val grouped = "2026-06-01, Asif Khan, 1,05,000\n2026-09-05, Asif Khan, 70,000\n2026-11-06, Asif Khan, 35,000\n2026-09-10, Nadia, 28,000\n" +
            "2026-10-05, Nadia, 28,000\n2026-11-04, Nadia, 28,000\n2026-12-03, Nadia, 28,000\n2026-06-30, Bilal Traders, 3,00,000\n2026-12-10, Bilal Traders, 300,000"
        val o = s.compute(d + ("payments" to grouped))
        assertEquals("35,000", o.items[0].second); assertEquals(s.compute(d).items, o.items); assertEquals(s.compute(d).rows, o.rows)
    }
}
