package com.smallapps.roadtripsplitter

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test

class LogicTest {
    @Test fun byStretch() {
        // Route 100 km at 2/km fuel + 1.5/km tolls. 0-50 km: 175 split by 2 = 87.5 each; 50-100 km: 175 to A. Fixed 20 -> 10 each.
        val s = shares(listOf(Rider("A", 100.0), Rider("B", 50.0)), 2.0, 150.0, 20.0)
        assertEquals(272.5, s[0].second, 1e-9); assertEquals(97.5, s[1].second, 1e-9); assertEquals(370.0, s.sumOf { it.second }, 1e-9)
    }
    @Test fun screen() {
        // 265/13 = 20.3846 per km, route 380 km: fuel 7,746.15 + tolls 900 = 8,646.15 + 600 fixed = 9,246.
        // 0-190 km: 4,323.08 / 3 = 1,441.03; 190-380 km: 4,323.08 / 2 = 2,161.54. Ali 3,802.56, Usman 1,641.03.
        val sp = buildSpec(); val o = sp.compute(sp.defaults())
        assertEquals("9,246", o.items[0].second); assertEquals("20.38", o.items[1].second); assertEquals("380 km", o.items[2].second); assertEquals("3,082", o.items[3].second)
        assertEquals(listOf("Ali", "380", "3,803"), o.rows[0]); assertEquals(listOf("Usman", "190", "1,641"), o.rows[2])
    }
    @Test fun allSame() { val s = shares(listOf(Rider("A", 10.0), Rider("B", 10.0), Rider("C", 10.0)), 3.0, 0.0, 0.0); s.forEach { assertEquals(10.0, it.second, 1e-9) } }
    @Test fun bad() {
        assertThrows(InputError::class.java) { parseRiders("Ali, 100") }
        assertThrows(InputError::class.java) { parseRiders("Ali, 100\nSara") }
        assertThrows(InputError::class.java) { parseRiders("Ali, 100\nSara, -5") }
        val sp = buildSpec(); assertThrows(InputError::class.java) { sp.compute(sp.defaults() + ("avg" to "0")) }
    }

    @Test fun groupedKmAreRead() {
        val r = parseRiders("Ali, 1,250\nSara, 800")
        assertEquals(1250.0, r[0].km, 0.0); assertEquals(800.0, r[1].km, 0.0)
    }

    @Test fun oneGetsOffHalfway() {
        // 250 a litre at 10 km/l = 25 a km. 0-50 km: 1,250 / 3 = 416.67 each; 50-100 km: 1,250 / 2 = 625 for A and B.
        // Fixed 300 = 100 each. A 1,141.67, C 516.67; trip total 2,800, equal split 933.
        val sp = buildSpec()
        val o = sp.compute(mapOf("riders" to "A, 100\nB, 100\nC, 50", "avg" to "10", "price" to "250", "tolls" to "", "fixed" to "300"))
        assertEquals("2,800", o.items[0].second); assertEquals("25.00", o.items[1].second); assertEquals("933", o.items[3].second)
        assertEquals(listOf("A", "100", "1,142"), o.rows[0]); assertEquals(listOf("C", "50", "517"), o.rows[2])
        assertEquals("Line 3: write name, km ridden, like \"Ali, 380\".", assertThrows(InputError::class.java) { parseRiders("A, 100\n\nB 50") }.message)
    }
}
