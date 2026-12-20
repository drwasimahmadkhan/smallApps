package com.smallapps.deliverytracker

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test
import java.time.LocalDate

class LogicTest {
    private val s = buildSpec()
    private val d = s.defaults() + ("today" to "2026-12-16")
    @Test fun defaults() {
        // Owed by courier: Faraz 2,800 + Zara 2,600 = 5,400. On the way: 5,100 + 3,900 + 1,800 = 10,800 in 3 parcels.
        // LEO-2002 booked 9 Dec is 7 days old (> 5). Finished 4: 3 delivered = 75%. Return loss 250 + 150 = 400.
        // Charges 7 x 250 + 150 = 1,900. Received: Saima 3,500.
        val o = s.compute(d)
        assertEquals("5,400", o.items[0].second); assertEquals("10,800", o.items[1].second); assertEquals("3", o.items[2].second)
        assertEquals("LEO-2002 (7 days)", o.items[3].second); assertEquals("75% (3 delivered, 1 returned)", o.items[4].second)
        assertEquals("400", o.items[5].second); assertEquals("1,900", o.items[6].second); assertEquals("3,500", o.items[7].second)
        assertEquals(listOf("TCS-1001", "Saima", "Lahore", "3,500", "Delivered, COD paid"), o.rows[0])
        assertEquals("In transit, 7 days, late", o.rows[3][4]); assertEquals("In transit, 2 days", o.rows[5][4]); assertEquals("Booked, today", o.rows[6][4])
    }
    @Test fun nothingFinished() {
        val o = s.compute(d + ("parcels" to "2026-12-15, A1, Ali, Lahore, 0, in transit"))
        assertEquals("—", o.items[4].second); assertEquals("None", o.items[3].second); assertEquals("In transit, 1 day", o.rows[0][4])
    }
    @Test fun parsing() {
        val p = parseParcels("2026-12-01, X1, Ali, Lahore, 1500, Delivered, Remitted", LocalDate.of(2026, 12, 16))
        assertEquals("delivered", p[0].status); assertEquals(true, p[0].remitted); assertEquals(1500.0, p[0].cod, 0.0)
    }
    @Test fun bad() {
        val t = LocalDate.of(2026, 12, 16)
        assertThrows(InputError::class.java) { parseParcels("2026-12-01, X1, Ali, Lahore, 1500, lost", t) }
        assertThrows(InputError::class.java) { parseParcels("2026-12-01, X1, Ali, Lahore, 1500, transit, remitted", t) }
        assertThrows(InputError::class.java) { parseParcels("2026-12-20, X1, Ali, Lahore, 1500, booked", t) }
        assertThrows(InputError::class.java) { parseParcels("2026-12-01, X1, Ali, Lahore, 1500, booked\n2026-12-02, x1, Sara, Lahore, 900, booked", t) }
        val e = assertThrows(InputError::class.java) { parseParcels("2026-12-01, X1, Ali, Lahore, -5, booked", t) }
        assertEquals("COD on line 1 must be at least 0.", e.message)
    }

    @Test fun groupedCodIsRead() {
        val p = parseParcels("2026-12-05, TCS-1002, Faraz, Karachi, 12,800, delivered", LocalDate.of(2026, 12, 16))[0]
        assertEquals(12800.0, p.cod, 0.0); assertEquals("delivered", p.status)
        // Written with no spaces: still 6 fields, COD 2,800 read whole.
        val q = parseParcels("2026-12-05,TCS-1002,Faraz,Karachi,2,800,delivered", LocalDate.of(2026, 12, 16))[0]
        assertEquals(2800.0, q.cod, 0.0); assertEquals("Karachi", q.city)
    }
}
