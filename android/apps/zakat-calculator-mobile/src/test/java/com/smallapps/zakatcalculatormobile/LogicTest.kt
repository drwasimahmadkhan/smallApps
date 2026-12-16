package com.smallapps.zakatcalculatormobile

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Assert.assertFalse
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    @Test fun twoAndAHalfPercentAboveNisab() { val z = zakat(300000.0, 0.0, 0.0, 0.0, 0.0, 0.0, 4000.0, 0.0, goldStandard = false); assertTrue(z.eligible); assertEquals(7500.0, z.due, 1e-9) }
    @Test fun nothingBelowNisab() { val z = zakat(1000.0, 0.0, 0.0, 0.0, 0.0, 0.0, 4000.0, 0.0, goldStandard = false); assertFalse(z.eligible); assertEquals(0.0, z.due, 0.0) }
    @Test fun debtsReduceWealth() { assertEquals(60000.0, zakat(100000.0, 0.0, 0.0, 0.0, 0.0, 0.0, 4000.0, 40000.0, goldStandard = false).net, 1e-9) }
    @Test fun defaults() {
        // 200,000 cash + 2 tola x 350,000 = 900,000; silver nisab 612.36 g / 11.6638 g x 4,000 = 210,003.60; 2.5% = 22,500.
        val o = spec.compute(spec.defaults())
        assertEquals("22,500.00", o.items[0].second); assertEquals("900,000.00", o.items[1].second); assertEquals("210,003.60", o.items[2].second)
        assertEquals(listOf("Gold", "700,000.00"), o.rows[3])
        // Gold nisab 7.5 tola x 350,000 = about 2,625,045, so the same wealth is below it.
        assertEquals("No", spec.compute(spec.defaults() + ("standard" to "Gold")).items[3].second)
    }
    @Test fun bad() {
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("cash" to "abc")) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("silverRate" to "0")) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("debts" to "-5")) }
    }
}
