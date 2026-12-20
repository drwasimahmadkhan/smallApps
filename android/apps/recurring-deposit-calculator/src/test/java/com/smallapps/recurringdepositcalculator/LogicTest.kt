package com.smallapps.recurringdepositcalculator

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    @Test fun zeroRate() { assertEquals(1200.0, rdMaturity(100.0, 0.0, 12), 1e-9) }
    @Test fun oneQuarter() { assertEquals(100 * (Math.pow(1.025, 1 / 3.0) + Math.pow(1.025, 2 / 3.0) + 1.025), rdMaturity(100.0, 10.0, 3), 1e-9) }
    @Test fun closedForm() {
        // Standard bank formula M = P((1+i)^n - 1) / (1 - (1+i)^(-1/3)), i = 10%/4, n = 8 quarters -> 266,439.55.
        val i = 0.025; assertEquals(10000 * (Math.pow(1 + i, 8.0) - 1) / (1 - Math.pow(1 + i, -1 / 3.0)), rdMaturity(10000.0, 10.0, 24), 1e-6)
        val o = spec.compute(spec.defaults())
        assertEquals("266,439.55", o.items[0].second); assertEquals("240,000.00", o.items[1].second); assertEquals("26,439.55", o.items[2].second)
        assertEquals(listOf("12", "120,000.00", "126,646.03"), o.rows[0]); assertEquals("266,439.55", o.rows[1][2])
    }
    @Test fun oddLength() { assertEquals(listOf("12", "15"), spec.compute(spec.defaults() + ("months" to "15")).rows.map { it[0] }); assertTrue(rdMaturity(10000.0, 10.0, 24) > 240000.0) }
    @Test fun bad() {
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("months" to "0")) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("rate" to "60")) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("monthly" to "-100")) }
    }

    @Test fun handWorkedYear() {
        // 5,000 a month at 8% (2% a quarter) for 12 months: 5,000 x (1.02^(1/3) + 1.02^(2/3) + ... + 1.02^4)
        // = 5,000 x 12.529326 = 62,646.63; deposited 60,000; interest 2,646.63 = 4.2% of the maturity value.
        val o = spec.compute(mapOf("monthly" to "5,000", "rate" to "8", "months" to "12"))
        assertEquals("62,646.63", o.items[0].second); assertEquals("60,000.00", o.items[1].second); assertEquals("2,646.63", o.items[2].second); assertEquals("4.2%", o.items[3].second)
        assertEquals(listOf(listOf("12", "60,000.00", "62,646.63")), o.rows)
    }
    @Test fun friendlyMessages() {
        assertEquals("Enter a valid number for Monthly deposit.", assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("monthly" to "ten thousand")) }.message)
        assertEquals("Months must be a whole number.", assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("months" to "12.5")) }.message)
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("monthly" to "1e300")) }
    }
}
