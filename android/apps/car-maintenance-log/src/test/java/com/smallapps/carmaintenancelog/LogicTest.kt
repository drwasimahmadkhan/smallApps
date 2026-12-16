package com.smallapps.carmaintenancelog

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    val d = buildSpec().defaults() + ("today" to "2026-12-16")
    @Test fun defaults() {
        val o = buildSpec().compute(d)
        assertEquals("Air filter, Battery", o.items[0].second); assertEquals("Engine oil", o.items[1].second); assertEquals("Brake pads by 2027-01-28", o.items[2].second)
        assertEquals(listOf("Engine oil", "300 km left", "2026-12-22", "Due soon"), o.rows.first { it[0] == "Engine oil" })
        assertEquals(listOf("Brake pads", "2,100 km left", "2027-01-28", "OK"), o.rows.first { it[0] == "Brake pads" })
        assertEquals(listOf("Air filter", "2,900 km over", "2026-10-18", "Overdue"), o.rows[0])
        assertEquals(listOf("Tuning", "7,100 km left", "2027-04-05", "OK"), o.rows.first { it[0] == "Tuning" })
    }
    @Test fun needsLimit() { assertThrows(InputError::class.java) { parseServices("Oil, 100, -, 2026-01-01, -") } }
}
