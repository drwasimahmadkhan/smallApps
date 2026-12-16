package com.smallapps.heartratezones

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    @Test fun tanaka() = assertEquals(180, maxHr(40.0))
    @Test fun karvonen() { assertEquals(Triple("Zone 2 – light (endurance)", 144, 158), zones(200, 60)[1]); assertEquals(120, zones(200, null)[1].second) }
    @Test fun restAboveMax() { val s = buildSpec(); assertThrows(InputError::class.java) { s.compute(s.defaults() + mapOf("rest" to "110", "max" to "105")) } }
    @Test fun table() { val s = buildSpec(); assertEquals(5, s.compute(s.defaults()).rows.size) }
}
