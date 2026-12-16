package com.smallapps.timetracker

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    @Test fun defaults() {
        val o = buildSpec().compute(buildSpec().defaults())
        assertEquals("7 h 40 min", o.items[0].second); assertEquals("6 h 35 min (86%)", o.items[1].second); assertEquals("19,083", o.items[2].second)
        assertEquals(listOf("Client website", "5 h 15 min", "68%", "15,750"), o.rows[0]); assertEquals("—", o.rows[2][3])
    }
    @Test fun midnight() = assertEquals(90L, parseBlocks("Night, 23:30-01:00")[0].minutes)
    @Test fun bad() { assertThrows(InputError::class.java) { parseBlocks("Work, 9-5") } }
}
