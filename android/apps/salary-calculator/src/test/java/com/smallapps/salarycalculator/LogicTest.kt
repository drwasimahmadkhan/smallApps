package com.smallapps.salarycalculator

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    @Test fun defaults() {
        // Gross 80,000 + 36,000 + 8,000 + 6,000 = 130,000; deductions 4,500 + 8% of 80,000 + 400 = 11,300.
        val o = spec.compute(spec.defaults())
        assertEquals("130,000.00", o.items[0].second); assertEquals("11,300.00", o.items[1].second); assertEquals("118,700.00", o.items[2].second)
        assertEquals("1,424,400.00", o.items[3].second); assertEquals("91.3%", o.items[4].second); assertEquals(listOf("− Provident fund", "6,400.00", "76,800.00"), o.rows[5])
    }
    @Test fun percentOfBasic() { assertEquals(5000.0, parseLines("Fund 10%", 50000.0, "D")[0].amount, 1e-9); assertEquals(1500.0, parseLines("Bonus 1,500", 0.0, "A")[0].amount, 1e-9) }
    @Test fun noExtras() { val o = spec.compute(mapOf("basic" to "50000", "allow" to "", "ded" to "")); assertEquals("50,000.00", o.items[2].second) }
    @Test fun bad() {
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("ded" to "tax")) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("ded" to "Loan 999999")) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("basic" to "-1")) }
    }
}
