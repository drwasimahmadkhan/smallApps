package com.smallapps.cashcounter

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    @Test fun total() { val c = countCash(mapOf(5000 to 2, 100 to 3, 1 to 4)); assertEquals(10304L, c.total); assertEquals(9, c.notes); assertEquals(3, c.rows.size) }
    @Test fun shortAndExtra() {
        val s = buildSpec()
        assertEquals("Rs 100 short", s.compute(s.defaults() + ("expected" to "18400")).items[2].second)
        assertEquals("Matches", s.compute(s.defaults() + ("expected" to "18300")).items[2].second)
    }
    @Test fun negative() { val s = buildSpec(); assertThrows(InputError::class.java) { s.compute(s.defaults() + ("d10" to "-1")) } }
}
