package com.smallapps.udhaarcreditbook

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    @Test fun defaults() {
        val o = buildSpec().compute(buildSpec().defaults())
        assertEquals("3,000", o.items[0].second); assertEquals("10,000", o.items[1].second); assertEquals("7,000 you owe", o.items[2].second)
        assertEquals(listOf("Sana", "You owe 10,000", "2026-11-01"), o.rows[0]); assertEquals("Settled", o.rows[2][1])
    }
    @Test fun needsSign() { assertThrows(InputError::class.java) { parseEntries("Aslam, 500") } }
}
