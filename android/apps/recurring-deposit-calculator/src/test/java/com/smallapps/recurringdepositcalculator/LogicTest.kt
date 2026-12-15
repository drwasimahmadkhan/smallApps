package com.smallapps.recurringdepositcalculator

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    @Test fun zeroRate() = assertEquals(1200.0, rdMaturity(100.0, 0.0, 12), 1e-9)
    @Test fun oneQuarter() = assertEquals(100 * (Math.pow(1.025, 1 / 3.0) + Math.pow(1.025, 2 / 3.0) + 1.025), rdMaturity(100.0, 10.0, 3), 1e-9)
    @Test fun grows() = assertTrue(rdMaturity(10000.0, 10.0, 24) > 240000.0)
}
