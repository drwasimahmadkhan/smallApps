package com.smallapps.attendancecalculatormobile

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    @Test fun needMore() { val a = attendance(42, 60, 75.0); assertEquals(70.0, a.pct, 1e-9); assertEquals(12, a.needToAttend); assertEquals(0, a.canMiss) }
    @Test fun canMiss() { val a = attendance(45, 50, 75.0); assertEquals(0, a.needToAttend); assertEquals(10, a.canMiss) }
    @Test fun exactTarget() { val a = attendance(3, 4, 75.0); assertEquals(0, a.needToAttend); assertEquals(0, a.canMiss) }
    @Test fun invalid() { assertThrows(InputError::class.java) { attendance(5, 4, 75.0) } }
    @Test fun hundredPercent() = assertEquals(Int.MAX_VALUE, attendance(3, 4, 100.0).needToAttend)
}
