package com.smallapps.goldratecalculator

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    @Test fun oneTola24k() = assertEquals(350000.0, goldValue(TOLA_G, 24, 350000.0, 0.0).first, 1e-6)
    @Test fun karat22() = assertEquals(350000.0 * 22 / 24, goldValue(TOLA_G, 22, 350000.0, 0.0).first, 1e-6)
    @Test fun units() = assertEquals(TOLA_G * 2, toGrams(1.0, 6.0, 48.0, 0.0), 1e-9)
    @Test fun noWeight() { val s = buildSpec(); assertThrows(InputError::class.java) { s.compute(s.defaults() + ("tola" to "0")) } }
}
