package com.smallapps.areameasuremarla

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    @Test fun plot() {
        // 30 x 60 ft = 1,800 sq ft = 8 marla of 225 sq ft = 0.4 kanal = 200 sq yards.
        val o = spec.compute(spec.defaults())
        assertEquals("30 x 60 ft plot, marla of 225 sq ft", o.items[3].second)
        assertEquals("8", o.items[0].second); assertEquals("0.4", o.items[1].second); assertEquals("1,800", o.items[2].second); assertEquals(listOf("Square yards (gaz)", "200"), o.rows[1])
    }
    @Test fun kanalToAcre() {
        // Revenue units: 8 kanal x 20 marla x 272.25 sq ft = 43,560 sq ft = exactly 1 acre.
        assertEquals(1.0, convert(8.0, "Kanal", 272.25)["Acre (43,560 sq ft)"]!!, 1e-12)
        // With a 225 sq ft marla, 8 kanal is 36,000 sq ft, only 0.8264 acre (36,000 / 43,560).
        assertEquals(0.82645, convert(8.0, "Kanal", 225.0)["Acre (43,560 sq ft)"]!!, 1e-5)
        // 1 hectare = 10,000 sq m = 107,639.1 sq ft = 2.4711 acres.
        assertEquals(2.47105, convert(1.0, "Hectare", 225.0)["Acre (43,560 sq ft)"]!!, 1e-5)
    }
    @Test fun otherMarla() {
        // 1 kanal of 250 sq ft marla = 5,000 sq ft = 464.5152 square metres.
        val o = spec.compute(spec.defaults() + mapOf("value" to "1", "from" to "Kanal", "marla" to "250 sq ft (some schemes)"))
        assertEquals("5,000", o.items[2].second); assertEquals("464.5152", o.rows[2][1])
        assertEquals("1 kanal, marla of 250 sq ft", o.items[3].second)
        // Lakh-style grouping is accepted: 1,00,000 sq ft = 100,000 sq ft = 444.444 marla of 225.
        val lakh = spec.compute(spec.defaults() + mapOf("value" to "1,00,000", "from" to "Square feet"))
        assertEquals("100,000", lakh.items[2].second); assertEquals("444.444", lakh.items[0].second)
    }
    @Test fun bad() {
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("len" to "0")) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("value" to "-3")) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("wid" to "wide")) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("len" to "30,5")) } // not silently 305
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("len" to "")) }
        val e = assertThrows(InputError::class.java) { spec.compute(spec.defaults() + mapOf("value" to "2", "from" to "Acre (8 kanal)")) }
        assertEquals("Pick the unit of the area.", e.message)
    }
}
