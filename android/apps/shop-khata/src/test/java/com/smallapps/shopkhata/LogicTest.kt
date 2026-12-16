package com.smallapps.shopkhata

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    val d = buildSpec().defaults() + ("today" to "2026-12-16")
    @Test fun defaults() {
        val o = buildSpec().compute(d)
        assertEquals("9,450", o.items[0].second); assertEquals("3", o.items[1].second); assertEquals("2", o.items[2].second)
        assertEquals(listOf("Naseem Bibi", "6,500", "Never", "Over limit, no payment in 92 days"), o.rows[0])
        assertEquals(listOf("Rashid", "2,000", "2026-11-01", "No payment in 45 days"), o.rows[1])
        assertEquals("OK", o.rows[2][3]); assertEquals("Clear", o.rows[3][3])
    }
    @Test fun bad() { assertThrows(InputError::class.java) { parseKhata("2026-11-05, Rashid, 3200") } }
}
