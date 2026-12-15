package com.smallapps.zakatcalculatormobile

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    @Test fun twoAndAHalfPercentAboveNisab() {
        val z = zakat(300000.0, 0.0, 0.0, 0.0, 0.0, 0.0, 4000.0, 0.0, goldStandard = false)
        assertTrue(z.eligible)
        assertEquals(7500.0, z.due, 1e-9)
    }

    @Test fun nothingBelowNisab() {
        val z = zakat(1000.0, 0.0, 0.0, 0.0, 0.0, 0.0, 4000.0, 0.0, goldStandard = false)
        assertFalse(z.eligible)
        assertEquals(0.0, z.due, 0.0)
    }

    @Test fun debtsReduceWealth() {
        val z = zakat(100000.0, 0.0, 0.0, 0.0, 0.0, 0.0, 4000.0, 40000.0, goldStandard = false)
        assertEquals(60000.0, z.net, 1e-9)
    }

    @Test fun specDefaultsWorkAndBadInputIsFriendly() {
        val spec = buildSpec()
        assertEquals("Zakat due", spec.compute(spec.defaults()).items[0].first)
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("cash" to "abc")) }
    }
}
