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
        assertEquals(20.0, get("Area", 1.0, "Kanal (20 marla)", "Marla (225 sq ft)"), 1e-9)
        assertEquals(1024.0, get("Data", 1.0, "KiB", "Bytes"), 0.0)
    }
    @Test fun wrongUnitForCategory() { assertThrows(InputError::class.java) { convert("Length", 1.0, "Kilograms") } }
    @Test fun spec() {
        val s = buildSpec()
        assertTrue(s.compute(s.defaults()).items.isNotEmpty())
        assertEquals("2.204623", s.compute(mapOf("value" to "1", "from" to "Weight · Kilograms")).items.first { it.first == "Pounds" }.second)
    }
}
