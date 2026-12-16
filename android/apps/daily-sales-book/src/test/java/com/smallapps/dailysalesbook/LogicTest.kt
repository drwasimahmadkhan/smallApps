package com.smallapps.dailysalesbook

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    @Test fun defaults() {
        val o = buildSpec().compute(buildSpec().defaults())
        assertEquals("18,140", o.items[0].second); assertEquals("1,630 (without 1 item with no cost)", o.items[1].second)
        assertEquals("9.4%", o.items[2].second); assertEquals("130", o.items[3].second); assertEquals("Eggs (dozen)", o.items[4].second)
        assertEquals(listOf("Soap", "8", "880", "—"), o.rows[5])
    }
    @Test fun bad() { assertThrows(InputError::class.java) { parseSales("Sugar, 0, 10") } }
}
