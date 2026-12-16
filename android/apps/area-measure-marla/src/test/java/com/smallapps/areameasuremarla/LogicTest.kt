package com.smallapps.areameasuremarla

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    @Test fun plot() { val s = buildSpec(); val o = s.compute(s.defaults()); assertEquals("8", o.items[0].second); assertEquals("0.4", o.items[1].second) }
    @Test fun kanalToAcre() = assertEquals(1.0, convert(8.0, "Kanal", 272.25)["Acre (8 kanal)"]!!, 1e-12)
    @Test fun badLength() { val s = buildSpec(); assertThrows(InputError::class.java) { s.compute(s.defaults() + ("len" to "0")) } }
}
