package com.smallapps.salarycalculator

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    @Test fun defaults() {
        val s = buildSpec(); val o = s.compute(s.defaults())
        assertEquals("130,000.00", o.items[0].second)
        assertEquals("11,300.00", o.items[1].second) // 4500 + 6400 + 400
        assertEquals("118,700.00", o.items[2].second)
    }
    @Test fun percentOfBasic() = assertEquals(5000.0, parseLines("Fund 10%", 50000.0, "D")[0].amount, 1e-9)
    @Test fun badLine() { val s = buildSpec(); assertThrows(InputError::class.java) { s.compute(s.defaults() + ("ded" to "tax")) } }
    @Test fun negativeNet() { val s = buildSpec(); assertThrows(InputError::class.java) { s.compute(s.defaults() + ("ded" to "Loan 999999")) } }
}
