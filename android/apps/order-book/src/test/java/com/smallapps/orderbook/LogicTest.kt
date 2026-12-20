package com.smallapps.orderbook

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.LocalDate

class LogicTest {
    private val s = buildSpec()
    private val d = s.defaults() + ("today" to "2026-12-16")
    @Test fun defaults() {
        // To deliver: Kamran (15th, late), Mrs Rizvi (today), Sana (18th), Ayesha (22nd). Within 3 days after today: Sana only.
        // Balances: Sana 4,500 + Rizvi 0 + Kamran 13,000 + Hina 2,600 + Usman 0 (paid) + Ayesha 2,000 = 22,100.
        // Value (Bilal cancelled): 6,500 + 4,000 + 18,000 + 3,600 + 1,800 + 3,000 = 36,900; advances 13,000.
        val o = s.compute(d)
        assertEquals("4", o.items[0].second); assertEquals("Mrs Rizvi", o.items[1].second); assertEquals("Kamran", o.items[2].second)
        assertEquals("1", o.items[3].second); assertEquals("22,100", o.items[4].second); assertEquals("13,000", o.items[5].second); assertEquals("36,900", o.items[6].second)
        assertEquals(listOf("Kamran", "Wedding mithai 10 kg", "2026-12-15", "1 day late", "13,000"), o.rows[0])
        assertEquals(listOf("Today", "in 2 days", "in 6 days"), o.rows.subList(1, 4).map { it[3] })
        assertEquals(listOf("Usman", "Hina", "Bilal"), o.rows.subList(4, 7).map { it[0] })
        assertEquals("Delivered, collect 2,600", o.rows[5][3]); assertEquals(listOf("Cancelled", "—"), o.rows[6].subList(3, 5))
    }
    @Test fun hideDone() { val o = s.compute(d + ("showDone" to "false")); assertEquals(4, o.rows.size); assertEquals("Ayesha", o.rows[3][0]) }
    @Test fun statuses() {
        val o = Order("A", "x", 100.0, 0.0, LocalDate.of(2026, 12, 17), false, false, false)
        assertEquals("Tomorrow", status(o, LocalDate.of(2026, 12, 16))); assertEquals("3 days late", status(o, LocalDate.of(2026, 12, 20)))
        assertEquals("Done", status(o.copy(delivered = true, paid = true), LocalDate.of(2026, 12, 20)))
    }
    @Test fun bad() {
        assertThrows(InputError::class.java) { parseOrders("Sana, Cake, 6500, 2000") }
        assertThrows(InputError::class.java) { parseOrders("Sana, Cake, 6500, 7000, 2026-12-18") }
        assertThrows(InputError::class.java) { parseOrders("Sana, Cake, 6500, 2000, 2026-12-18, sent") }
        assertThrows(InputError::class.java) { parseOrders("Sana, Cake, abc, 2000, 2026-12-18") }
        val e = assertThrows(InputError::class.java) { s.compute(d + ("window" to "0")) }
        assertEquals("Days ahead must be at least 1.", e.message)
    }

    @Test fun groupedAmountsAreRead() {
        val o = parseOrders("Sana, Cake 2 kg, 6,500, 2,000, 2026-12-18, delivered")[0]
        assertEquals(6500.0, o.amount, 0.0); assertEquals(2000.0, o.advance, 0.0); assertTrue(o.delivered)
    }
}
