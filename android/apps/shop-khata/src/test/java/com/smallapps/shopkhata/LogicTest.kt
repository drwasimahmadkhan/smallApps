package com.smallapps.shopkhata

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test

class LogicTest {
    private val d = buildSpec().defaults() + ("today" to "2026-12-16")
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().compute(d + m)
    @Test fun defaults() {
        // Rashid 3,200 + 1,800 - 3,000 = 2,000, last paid 1 Nov (45 days); Naseem 6,500 > 5,000, never paid since 15 Sep (92 days);
        // Haji Sahib 0; Kamran 950 since 10 Dec. Total 9,450; credit 14,850; payments 5,400.
        val o = run()
        assertEquals("9,450", o.items[0].second); assertEquals("3", o.items[1].second); assertEquals("2", o.items[2].second)
        assertEquals("14,850", o.items[3].second); assertEquals("5,400", o.items[4].second); assertEquals("0", o.items[5].second)
        assertEquals(listOf("Naseem Bibi", "6,500", "Never", "Over limit, no payment in 92 days"), o.rows[0])
        assertEquals(listOf("Rashid", "2,000", "2026-11-01", "No payment in 45 days"), o.rows[1])
        assertEquals("OK", o.rows[2][3]); assertEquals("Clear", o.rows[3][3])
    }
    @Test fun advance() {
        val o = run(mapOf("list" to "2026-12-01, Ali, +500\n2026-12-02, ali, -800"))
        assertEquals(listOf("Ali", "-300", "2026-12-02", "Paid in advance"), o.rows[0]); assertEquals("300", o.items[5].second); assertEquals("0", o.items[2].second)
    }
    @Test fun parse() { val e = parseKhata("2026-11-05, Rashid, +3200\n2026-11-06, Rashid, -200"); assertEquals(3200.0, e[0].amount, 0.0); assertEquals(-200.0, e[1].amount, 0.0) }
    @Test fun bad() {
        assertThrows(InputError::class.java) { parseKhata("2026-11-05, Rashid, 3200") }
        assertThrows(InputError::class.java) { parseKhata("2026-11-31, Rashid, +3200") }
        assertThrows(InputError::class.java) { parseKhata("2026-11-05, , +3200") }
        assertThrows(InputError::class.java) { run(mapOf("list" to "")) }
        assertThrows(InputError::class.java) { run(mapOf("limit" to "0")) }
    }

    @Test fun groupedAmountsAreRead() {
        val k = parseKhata("2026-11-05, Rashid, +3,200\n2026-11-09, Rashid, -1,25,000")
        assertEquals(3200.0, k[0].amount, 0.0); assertEquals(-125000.0, k[1].amount, 0.0)
    }

    @Test fun lakhAmountsAndFutureDates() {
        // Bashir: +1,25,000 on 1 Oct, -50,000 on 1 Nov, +8,400 on 1 Dec = 83,400 owed; last paid 1 Nov, 45 days before 16 Dec.
        val o = run(mapOf("list" to "2026-10-01, Bashir, +1,25,000\n2026-11-01, Bashir, -50,000\n2026-12-01, Bashir, +8,400", "limit" to "1,00,000"))
        assertEquals(listOf("Bashir", "83,400", "2026-11-01", "No payment in 45 days"), o.rows[0])
        assertEquals("83,400", o.items[0].second); assertEquals("133,400", o.items[3].second); assertEquals("50,000", o.items[4].second)
        // An entry dated after today would make "days since payment" negative, so it is refused.
        val e = assertThrows(InputError::class.java) { run(mapOf("list" to "2026-12-01, Ali, +500\n\n2026-12-20, Ali, -500")) }
        assertEquals("The date on line 3 (2026-12-20) is after today. Check the date or today's date.", e.message)
    }
}
