package com.smallapps.attendancecalculatormobile

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    @Test fun needMore() {
        // 42/60 = 70%; after 12 more in a row 54/72 = 75%.
        val a = attendance(42, 60, 75.0); assertEquals(70.0, a.pct, 1e-9); assertEquals(12, a.needToAttend); assertEquals(0, a.canMiss)
    }
    @Test fun canMiss() { val a = attendance(45, 50, 75.0); assertEquals(0, a.needToAttend); assertEquals(10, a.canMiss) }
    @Test fun exactTarget() { val a = attendance(3, 4, 75.0); assertEquals(0, a.needToAttend); assertEquals(0, a.canMiss) }
    @Test fun hundredPercent() { assertEquals(Int.MAX_VALUE, attendance(3, 4, 100.0).needToAttend); assertEquals("Not possible", spec.compute(mapOf("attended" to "3", "held" to "4", "target" to "100", "left" to "")).items[1].second) }
    @Test fun termLeft() {
        // 60 + 10 = 70 classes need 52.5 -> 53, i.e. 11 more of 10: impossible. 60 + 40 = 100 classes; 75 needed, so 33 of the 40 left; best possible (42 + 40) / 100 = 82%.
        val o = spec.compute(spec.defaults() + ("left" to "40"))
        assertEquals("82.00%", o.items[3].second); assertEquals("33", o.items[4].second)
        assertEquals("Not possible (11 needed)", spec.compute(spec.defaults() + ("left" to "10")).items[4].second)
    }
    @Test fun nearHundredTargetDoesNotOverflow() {
        // Target 99.996% from 0 of 100,000 needs 2,499,900,000 classes: report it as impractical, not "Not possible".
        val a = attendance(0, 100000, 99.996)
        assertTrue(a.needToAttend > 100000); assertTrue(a.needToAttend != Int.MAX_VALUE)
        val o = spec.compute(mapOf("attended" to "0", "held" to "100000", "target" to "99.996", "left" to ""))
        assertEquals("Over 100,000 classes: not realistic", o.items[1].second)
        // Already exactly at 99.996% (99,996 of 100,000) needs no more classes.
        assertEquals(0, attendance(99996, 100000, 99.996).needToAttend)
    }

    @Test fun invalid() {
        assertThrows(InputError::class.java) { attendance(5, 4, 75.0) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("target" to "0")) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("left" to "-2")) }
    }
}
