package com.smallapps.dailycashbook

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    @Test fun defaults() {
        val o = buildSpec().compute(buildSpec().defaults())
        assertEquals("32,950", o.items[0].second); assertEquals("24,050", o.items[1].second); assertEquals("6,100", o.items[2].second)
        assertEquals("50 short", o.items[3].second); assertEquals(listOf("supplier Ahmed", "", "3,500", "19,900"), o.rows[1])
    }
    @Test fun matches() = assertEquals("Matches", buildSpec().compute(buildSpec().defaults() + ("counted" to "32950")).items[3].second)
    @Test fun noCount() = assertEquals(3, buildSpec().compute(buildSpec().defaults() + ("counted" to "")).items.size)
    @Test fun bad() { assertThrows(InputError::class.java) { buildSpec().compute(buildSpec().defaults() + ("list" to "plus, 5")) } }
}
