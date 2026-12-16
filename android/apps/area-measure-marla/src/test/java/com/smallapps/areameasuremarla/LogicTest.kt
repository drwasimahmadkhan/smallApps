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
        assertEquals("8", o.items[0].second); assertEquals("0.4", o.items[1].second); assertEquals("1,800", o.items[2].second); assertEquals(listOf("Square yards (gaz)", "200"), o.rows[1])
    }
    @Test fun kanalToAcre() { assertEquals(1.0, convert(8.0, "Kanal", 272.25)["Acre (8 kanal)"]!!, 1e-12); assertEquals(43560.0, convert(1.0, "Acre (8 kanal)", 272.25)["Square feet"]!!, 1e-9) }
    @Test fun otherMarla() {
        // 1 kanal of 250 sq ft marla = 5,000 sq ft = 464.5152 square metres.
        val o = spec.compute(spec.defaults() + mapOf("value" to "1", "from" to "Kanal", "marla" to "250 sq ft (some schemes)"))
        assertEquals("5,000", o.items[2].second); assertEquals("464.5152", o.rows[2][1])
    }
    @Test fun bad() {
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("len" to "0")) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("value" to "-3")) }
        assertThrows(InputError::class.java) { spec.compute(spec.defaults() + ("wid" to "wide")) }
    }
}
