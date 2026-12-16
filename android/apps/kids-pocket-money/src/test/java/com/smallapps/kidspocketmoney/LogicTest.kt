package com.smallapps.kidspocketmoney

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    @Test fun defaults() {
        // 30% of 500 = 150 a week; (6,000 - 1,200) / 150 = 32 weeks; 150 x 52 = 7,800 a year.
        val o = spec.compute(spec.defaults())
        assertEquals("150.00", o.items[0].second); assertEquals("350.00", o.items[1].second); assertEquals("32 weeks", o.items[2].second); assertEquals("7,800.00", o.items[3].second)
        assertEquals(listOf("6 weeks", "2,100.00"), o.rows[0]); assertEquals("6,000.00", o.rows[5][1])
    }
    @Test fun daily() { val o = spec.compute(spec.defaults() + mapOf("every" to "Every day", "amount" to "100", "save" to "50")); assertEquals("96 days", o.items[2].second); assertEquals("18,250.00", o.items[3].second) }
    @Test fun reachedOrStuck() {
        assertEquals("Already there", spec.compute(spec.defaults() + ("have" to "7000")).items[2].second)
        assertEquals("Save a little to get there", spec.compute(spec.defaults() + ("save" to "0")).items[2].second)
        assertTrue(spec.compute(spec.defaults() + mapOf("save" to "0.0001", "goal" to "100000000")).items[2].second.startsWith("Over 10,000"))
    }
    @Test fun bad() {
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("save" to "120")) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("amount" to "0")) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("have" to "-5")) }
    }
}
