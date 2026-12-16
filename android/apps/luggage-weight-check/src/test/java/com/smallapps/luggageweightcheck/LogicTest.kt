package com.smallapps.luggageweightcheck

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val s = buildSpec()
    @Test fun defaults() {
        // Checked 24.2 + 12.6 = 36.8 of 40; cabin 7.5 of 7; big suitcase 1.2 over 23; small has 10.4 kg room.
        val o = s.compute(s.defaults())
        assertEquals("Over the limit", o.items[0].second); assertEquals("36.8 of 40 kg", o.items[1].second); assertEquals("3.2 kg", o.items[2].second); assertEquals("44.3 kg", o.items[4].second)
        assertEquals("Big suitcase is 1.2 kg over the 23 kg piece limit.\nCabin bags are 0.5 kg over.\nMove 1.2 kg from Big suitcase to Small suitcase.\nMove 0.5 kg from the cabin bag into a checked bag.", o.text)
    }
    @Test fun ok() { val o = s.compute(s.defaults() + ("bags" to "Suitcase 22\nBag 5 cabin")); assertEquals("Within limits", o.items[0].second); assertEquals(null, o.text) }
    @Test fun fee() {
        // 30 + 15 = 45 kg checked, 5 over 40; at 2,000 per kg = 10,000
        val o = s.compute(s.defaults() + ("bags" to "A 30\nB 15") + ("fee" to "2000") + ("piece" to "0"))
        assertEquals("10,000.00", o.items[5].second); assertTrue(o.text!!.startsWith("Checked bags are 5 kg over."))
    }
    @Test fun pieces() { assertTrue(s.compute(s.defaults() + ("bags" to "A 5\nB 5\nC 5")).text!!.contains("3 checked pieces")); assertEquals(3, parseBags("Bag 2 23.5\nX 1 kg\nY 2 Cabin").size) }
    @Test fun bad() {
        assertThrows(InputError::class.java) { parseBags("Suitcase heavy") }
        assertThrows(InputError::class.java) { parseBags("") }
        assertThrows(InputError::class.java) { parseBags("Trunk 250") }
        assertThrows(InputError::class.java) { s.compute(s.defaults() + ("fee" to "lots")) }
    }
}
