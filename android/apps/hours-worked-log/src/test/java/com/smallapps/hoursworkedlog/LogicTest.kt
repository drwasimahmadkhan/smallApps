package com.smallapps.hoursworkedlog

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    @Test fun defaults() {
        // 495 + 595 + 455 + 610 + 240 = 2,395 min = 39 h 55; overtime over 8 h: 15 + 115 + 130 = 260 = 4 h 20; average 479 min.
        val o = spec.compute(spec.defaults())
        assertEquals("39 h 55 min", o.items[0].second); assertEquals("4 h 20 min", o.items[1].second); assertEquals("7 h 59 min", o.items[2].second); assertEquals(3, o.items.size)
        assertEquals(listOf("Thu", "10 h 10 min", "2 h 10 min"), o.rows[3])
    }
    @Test fun pay() { assertEquals("5,500.00", spec.compute(spec.defaults() + ("log" to "Mon, 09:00, 19:00, 0") + ("rate" to "500")).items[3].second) }
    @Test fun nightShift() { assertEquals("8 h 0 min", spec.compute(spec.defaults() + ("log" to "Sat, 22:00, 07:00, 60")).items[0].second) }
    @Test fun bad() {
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("log" to "Mon, 09:00, 10:00, 90")) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("rate" to "five hundred")) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("ot" to "0.5")) }
    }
}
