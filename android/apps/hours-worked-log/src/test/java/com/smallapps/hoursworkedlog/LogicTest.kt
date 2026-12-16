package com.smallapps.hoursworkedlog

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    @Test fun defaults() { val o = buildSpec().compute(buildSpec().defaults()); assertEquals("39 h 55 min", o.items[0].second); assertEquals("4 h 20 min", o.items[1].second); assertEquals(3, o.items.size) }
    @Test fun pay() { val o = buildSpec().compute(buildSpec().defaults() + ("log" to "Mon, 09:00, 19:00, 0") + ("rate" to "500")); assertEquals("5,500.00", o.items[3].second) }
    @Test fun nightShift() { assertEquals("8 h 0 min", buildSpec().compute(buildSpec().defaults() + ("log" to "Sat, 22:00, 07:00, 60")).items[0].second) }
    @Test fun longBreak() { assertThrows(InputError::class.java) { buildSpec().compute(buildSpec().defaults() + ("log" to "Mon, 09:00, 10:00, 90")) } }
}
