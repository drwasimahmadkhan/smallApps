package com.smallapps.luggageweightcheck

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    @Test fun defaults() {
        val o = buildSpec().compute(buildSpec().defaults())
        assertEquals("Over the limit", o.items[0].second); assertEquals("36.8 of 40 kg", o.items[1].second)
        assertEquals("Big suitcase is 1.2 kg over the 23 kg piece limit.\nCabin bags are 0.5 kg over.", o.text)
    }
    @Test fun ok() { val o = buildSpec().compute(buildSpec().defaults() + ("bags" to "Suitcase 22\nBag 5 cabin")); assertEquals("Within limits", o.items[0].second); assertEquals(null, o.text) }
    @Test fun pieces() { assertTrue(buildSpec().compute(buildSpec().defaults() + ("bags" to "A 5\nB 5\nC 5")).text!!.contains("3 checked pieces")) }
    @Test fun bad() { assertThrows(InputError::class.java) { parseBags("Suitcase heavy") } }
}
