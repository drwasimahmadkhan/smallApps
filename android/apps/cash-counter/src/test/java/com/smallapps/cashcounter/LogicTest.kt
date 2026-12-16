package com.smallapps.cashcounter

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    @Test fun total() { val c = countCash(mapOf(5000 to 2, 100 to 3, 1 to 4)); assertEquals(10304L, c.total); assertEquals(9, c.notes); assertEquals(3, c.rows.size) }
    @Test fun defaults() {
        // 2 x 5,000 + 7 x 1,000 + 13 x 100 = 18,300 in 22 notes.
        val o = spec.compute(spec.defaults())
        assertEquals("Rs 18,300", o.items[0].second); assertEquals("22", o.items[1].second); assertEquals(listOf("Rs 1000", "7", "7,000"), o.rows[1])
    }
    @Test fun shortAndExtra() {
        assertEquals("Rs 100 short", spec.compute(spec.defaults() + ("expected" to "18400")).items[2].second)
        assertEquals("Matches", spec.compute(spec.defaults() + ("expected" to "18300")).items[2].second)
        assertEquals("Rs 75 extra", spec.compute(spec.defaults() + ("d75" to "1") + ("expected" to "18300")).items[2].second)
    }
    @Test fun bad() {
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("d10" to "-1")) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("d10" to "1.5")) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("expected" to "abc")) }
    }
}
