package com.smallapps.bodymeasurementslog

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    @Test fun defaults() { val o = buildSpec().compute(buildSpec().defaults()); assertEquals("-5 cm", o.items[0].second); assertEquals("-2.5 cm", o.items[1].second); assertEquals("0.82 (below 0.85)", o.items[2].second) }
    @Test fun inches() { val o = buildSpec().compute(buildSpec().defaults() + ("unit" to "inches") + ("log" to "2026-01-01, 34, 40")); assertEquals("34 inches (86.4 cm)", o.items[3].second); assertEquals("0 inches", o.items[0].second) }
    @Test fun bad() { assertThrows(InputError::class.java) { buildSpec().compute(buildSpec().defaults() + ("log" to "2026-01-01, 80")) } }
}
