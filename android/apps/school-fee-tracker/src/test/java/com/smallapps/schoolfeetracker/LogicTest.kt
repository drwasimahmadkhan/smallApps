package com.smallapps.schoolfeetracker

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    @Test fun defaults() { val o = buildSpec().compute(buildSpec().defaults()); assertEquals("27,500", o.items[0].second); assertEquals("29,800", o.items[1].second); assertEquals("381,600", o.items[2].second) }
    @Test fun ahead() { assertEquals("0", buildSpec().compute(buildSpec().defaults() + ("months" to "3")).items[0].second) }
    @Test fun bad() { assertThrows(InputError::class.java) { buildSpec().compute(buildSpec().defaults() + ("kids" to "Ali, 100")) } }
}
