package com.smallapps.petrolcostsplitter

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    private fun run(m: Map<String, String>) = spec.compute(spec.defaults() + m)
    @Test fun withDriver() {
        // 120 km / 12 km per litre = 10 L x 250 = 2,500 + 100 tolls = 2,600 shared by 4 = 650 each.
        val s = split(120.0, 12.0, 250.0, 100.0, 3, true); assertEquals(10.0, s.litres, 1e-9); assertEquals(650.0, s.each, 1e-9); assertEquals(2600.0, s.total, 1e-9)
    }
    @Test fun passengersOnly() {
        assertEquals(1300.0, split(120.0, 12.0, 250.0, 100.0, 2, false).each, 1e-9)
        // Driver not paying: 2 passengers pay 1,300 each and the driver collects 2,600.
        val o = run(mapOf("km" to "120", "price" to "250", "extras" to "100", "riders" to "2", "driver" to "false"))
        assertEquals("1,300.00", o.items[0].second); assertEquals("2,600", o.items[2].second)
    }
    @Test fun defaults() {
        // 60 km / 12 = 5 L x 265 = 1,325 shared by 4 = 331.25, rounded up 332; driver collects 3 x 332 = 996; 1,325 / 60 = 22.08 a km.
        val o = spec.compute(spec.defaults())
        assertEquals("331.25", o.items[0].second); assertEquals("332", o.items[1].second); assertEquals("996", o.items[2].second)
        assertEquals("1,325.00", o.items[3].second); assertEquals("5.00 litres", o.items[4].second); assertEquals("60 km", o.items[5].second); assertEquals("22.08", o.items[6].second)
        // Round trip doubles the distance; an exact share is not rounded up: 2,650 / 4 = 662.50 -> 663, but 2,400 / 4 = 600 stays 600.
        assertEquals("662.50", run(mapOf("round" to "true")).items[0].second)
        assertEquals("600", run(mapOf("km" to "120", "price" to "240", "round" to "false")).items[1].second)
    }
    @Test fun nobody() {
        assertThrows(InputError::class.java) { split(1.0, 1.0, 1.0, 0.0, 0, false) }
        assertThrows(InputError::class.java) { run(mapOf("avg" to "0")) }
        assertThrows(InputError::class.java) { run(mapOf("riders" to "1.5")) }
        assertThrows(InputError::class.java) { run(mapOf("km" to "200000")) }
        assertTrue(assertThrows(InputError::class.java) { run(mapOf("price" to "Rs 265")) }.message!!.contains("valid number"))
    }
}
