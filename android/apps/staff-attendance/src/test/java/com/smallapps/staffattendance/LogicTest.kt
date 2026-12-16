package com.smallapps.staffattendance

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    @Test fun defaults() {
        val o = buildSpec().compute(buildSpec().defaults())
        assertEquals(listOf("Imran", "12", "1", "0", "92%", "OK"), o.rows[0]); assertEquals("12.5", o.rows[1][1])
        assertEquals(listOf("Akbar", "8", "3", "2", "62%", "Check"), o.rows[2])
        assertEquals("87.5%", o.items[0].second); assertEquals("4", o.items[1].second); assertEquals("Akbar", o.items[3].second)
    }
    @Test fun badLetter() { assertThrows(InputError::class.java) { parseAttendance("Ali: PPX") } }
}
