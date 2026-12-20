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
        // 200,000 cash + 2 tola x 350,000 = 900,000; silver nisab 52.5 tola x 4,000 = 210,000; 2.5% = 22,500.
        val o = spec.compute(spec.defaults())
        assertEquals("22,500.00", o.items[0].second); assertEquals("900,000.00", o.items[1].second); assertEquals("210,000.00", o.items[2].second)
        assertEquals(listOf("Gold", "700,000.00"), o.rows[3])
        // Gold nisab 7.5 tola x 350,000 = 2,625,000, so the same wealth is below it.
        val g = spec.compute(spec.defaults() + ("standard" to "Gold"))
        assertEquals("No", g.items[3].second); assertEquals("2,625,000.00", g.items[2].second); assertEquals("0.00", g.items[0].second)
    }
    @Test fun exactlyAtNisab() {
        // Wealth equal to nisab (52.5 x 4,000 = 210,000) is liable: 2.5% = 5,250.
        val z = zakat(210000.0, 0.0, 0.0, 0.0, 0.0, 0.0, 4000.0, 0.0, goldStandard = false)
        assertTrue(z.eligible); assertEquals(5250.0, z.due, 1e-9)
    }
    @Test fun bad() {
        // Gold held with no gold rate would silently count as nothing.
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("goldRate" to "0")) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("silver" to "10") + ("standard" to "Gold") + ("silverRate" to "")) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("cash" to "abc")) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("silverRate" to "0")) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("debts" to "-5")) }
    }
}
