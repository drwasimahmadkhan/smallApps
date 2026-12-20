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
        assertEquals("Rs 18,300", o.items[0].second); assertEquals("22", o.items[2].second); assertEquals(listOf("Rs 1,000", "7", "7,000"), o.rows[1])
        assertEquals("Rupees eighteen thousand three hundred only", o.items[1].second)
    }
    @Test fun shortAndExtra() {
        assertEquals("Rs 100 short", spec.compute(spec.defaults() + ("expected" to "18400")).items[3].second)
        assertEquals("Matches", spec.compute(spec.defaults() + ("expected" to "18300")).items[3].second)
        assertEquals("Rs 75 extra", spec.compute(spec.defaults() + ("d75" to "1") + ("expected" to "18300")).items[3].second)
    }
    @Test fun inWords() {
        // Pakistani grouping 1,23,45,678: 1 crore, 23 lakh, 45 thousand, 6 hundred, 78.
        assertEquals("one crore twenty-three lakh forty-five thousand six hundred seventy-eight", words(12_345_678))
        assertEquals("one lakh five", words(100_005))
        assertEquals("zero", words(0))
        assertEquals("one hundred twenty crore", words(1_200_000_000)) // crores above 99 are counted in words too
        val empty = spec.compute(spec.defaults() + mapOf("d5000" to "", "d1000" to "", "d100" to ""))
        assertEquals("Rs 0", empty.items[0].second); assertEquals("Rupees zero only", empty.items[1].second)
    }
    @Test fun bad() {
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("d10" to "-1")) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("d10" to "1.5")) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("expected" to "abc")) }
    }
}
