package com.smallapps.giftplanner

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    @Test fun defaults() {
        val o = buildSpec().compute(buildSpec().defaults())
        assertEquals("6,700", o.items[0].second); assertEquals("18,100 for 4 gifts", o.items[1].second); assertEquals("Left after all gifts" to "200", o.items[2])
        assertEquals(listOf("Hina", "perfume", "6,500", "No"), o.rows[0]); assertEquals("Yes", o.rows[5][3])
    }
    @Test fun badBought() { assertThrows(InputError::class.java) { parseGifts("A, b, 5, maybe") } }
}
