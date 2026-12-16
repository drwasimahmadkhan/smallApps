package com.smallapps.fuelstopsplanner

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    @Test fun lahoreKarachi() { val p = plan(1200.0, 13.0, 40.0, 100.0, 15.0, 265.0); assertEquals(442.0, p.stopEvery, 1e-9); assertEquals(2, p.stops); assertEquals(92.3, p.litres, 0.05) }
    @Test fun short() = assertEquals(0, plan(100.0, 13.0, 40.0, 100.0, 15.0, 1.0).stops)
    @Test fun halfTank() = assertEquals(1, plan(400.0, 13.0, 40.0, 50.0, 15.0, 1.0).stops)
}
