package com.smallapps.bloodpressurediary

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    @Test fun defaults() { val o = buildSpec().compute(buildSpec().defaults()); assertEquals("129/82", o.items[0].second); assertEquals("High, stage 1", o.items[1].second); assertEquals("Going down", o.items[2].second); assertEquals("73", o.items[3].second) }
    @Test fun categories() { assertEquals("Normal", category(118, 76)); assertEquals("Elevated", category(124, 78)); assertEquals("High, stage 2", category(150, 85)); assertEquals("Very high (seek care now)", category(185, 100)) }
    @Test fun bad() { assertThrows(InputError::class.java) { parseBp("2026-12-01 80/120") } }
}
