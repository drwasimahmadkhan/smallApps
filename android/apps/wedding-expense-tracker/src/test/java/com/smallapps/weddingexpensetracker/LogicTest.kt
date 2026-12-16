package com.smallapps.weddingexpensetracker

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    @Test fun defaults() { val o = buildSpec().compute(buildSpec().defaults()); assertEquals("2,510,000 of 2,500,000", o.items[0].second); assertEquals("1,000,000", o.items[1].second); assertEquals("Over by 10,000", o.items[3].second); assertEquals("Venue (barat)", o.rows[0][0]) }
    @Test fun under() { assertEquals("490,000", buildSpec().compute(buildSpec().defaults() + ("budget" to "3000000")).items[3].second) }
    @Test fun overpaid() { assertThrows(InputError::class.java) { buildSpec().compute(buildSpec().defaults() + ("costs" to "Dress, 100, 200")) } }
}
