package com.smallapps.percentagecalculatormobile

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    @Test fun modes() {
        assertEquals(30.0, percent(MODES[0], 15.0, 200.0), 1e-9)
        assertEquals(15.0, percent(MODES[1], 30.0, 200.0), 1e-9)
        assertEquals(25.0, percent(MODES[2], 80.0, 100.0), 1e-9)
        assertEquals(117.0, percent(MODES[3], 100.0, 17.0), 1e-9)
        assertEquals(150.0, percent(MODES[4], 200.0, 25.0), 1e-9)
    }
    @Test fun zero() { assertThrows(InputError::class.java) { percent(MODES[1], 1.0, 0.0) } }
    @Test fun spec() { val s = buildSpec(); assertEquals("360", s.compute(s.defaults()).items[0].second) }
}
