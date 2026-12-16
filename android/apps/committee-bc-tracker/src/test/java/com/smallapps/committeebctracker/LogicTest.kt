package com.smallapps.committeebctracker

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("now" to "2026-12") + m) }
    @Test fun now() { val o = run(); assertEquals("60,000.00", o.items[0].second); assertEquals("You", o.items[1].second); assertEquals("2026-12", o.items[2].second); assertEquals("30,000.00 of 60,000.00", o.items[3].second) }
    @Test fun finished() { assertEquals("Committee finished", run(mapOf("now" to "2027-06")).items[1].second) }
    @Test fun before() { val o = run(mapOf("now" to "2026-09")); assertEquals("Not started", o.items[1].second); assertEquals("0.00 of 60,000.00", o.items[3].second) }
    @Test fun one() { assertThrows(InputError::class.java) { run(mapOf("members" to "Ali")) } }
}
