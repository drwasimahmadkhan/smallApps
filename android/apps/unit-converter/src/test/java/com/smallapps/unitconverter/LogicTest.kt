package com.smallapps.unitconverter

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private fun get(c: String, x: Double, f: String, t: String) = convert(c, x, f).first { it.first == t }.second
    @Test fun values() {
        assertEquals(1.609344, get("Length", 1.0, "Miles", "Kilometres"), 1e-12)
        assertEquals(40.0, get("Weight", 1.0, "Maund", "Seer"), 1e-9)
        assertEquals(20.0, get("Area", 1.0, "Kanal (4,500 sq ft)", "Marla (225 sq ft)"), 1e-9)
        // Old marla: 272.25 sq ft, so a 5,445 sq ft kanal is 20 of them and 1 old marla = 1.21 new marla.
        assertEquals(20.0, get("Area", 1.0, "Kanal (5,445 sq ft)", "Marla (272.25 sq ft)"), 1e-9)
        assertEquals(1.21, get("Area", 1.0, "Marla (272.25 sq ft)", "Marla (225 sq ft)"), 1e-9)
        assertEquals(1024.0, get("Data", 1.0, "KiB", "Bytes"), 0.0)
        assertEquals(80.0, get("Weight", 1.0, "Seer", "Tola"), 1e-9)
    }
    @Test fun temperature() {
        assertEquals(212.0, get("Temperature", 100.0, "Celsius", "Fahrenheit"), 1e-9); assertEquals(-40.0, get("Temperature", -40.0, "Fahrenheit", "Celsius"), 1e-9)
        assertEquals(0.0, get("Temperature", 273.15, "Kelvin", "Celsius"), 1e-9); assertEquals(37.0, get("Temperature", 98.6, "Fahrenheit", "Celsius"), 1e-9)
    }
    @Test fun spec() {
        val s = buildSpec()
        assertTrue(s.compute(s.defaults()).items.isNotEmpty())
        assertEquals("2.204623", s.compute(mapOf("value" to "1", "from" to "Weight · Kilograms")).items.first { it.first == "Pounds" }.second)
        assertEquals("6.214e-07", s.compute(mapOf("value" to "1", "from" to "Length · Millimetres")).items.first { it.first == "Miles" }.second)
    }
    @Test fun oneTarget() {
        // 5 miles x 1.609344 = 8.04672 km; the chosen unit comes first and is not repeated below.
        val s = buildSpec()
        val o = s.compute(mapOf("value" to "5", "from" to "Length · Miles", "to" to "Length · Kilometres"))
        assertEquals("5 Miles" to "8.04672 Kilometres", o.items[0]); assertEquals(1, o.items.count { it.second.contains("Kilometres") || it.first == "Kilometres" })
        // 2,000 sq ft = 2,000 / 225 = 8.888889 marla.
        assertEquals("8.888889 Marla (225 sq ft)", s.compute(mapOf("value" to "2,000", "from" to "Area · Square feet", "to" to "Area · Marla (225 sq ft)")).items[0].second)
        assertThrows(InputError::class.java) { s.compute(mapOf("value" to "1", "from" to "Length · Miles", "to" to "Weight · Kilograms")) }
    }
    @Test fun wrongInput() {
        assertThrows(InputError::class.java) { convert("Length", 1.0, "Kilograms") }
        assertThrows(InputError::class.java) { convert("Length", -1.0, "Metres") }
        assertThrows(InputError::class.java) { convert("Temperature", -500.0, "Celsius") }
    }
}
