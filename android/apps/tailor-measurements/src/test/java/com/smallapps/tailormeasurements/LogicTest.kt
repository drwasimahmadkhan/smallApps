package com.smallapps.tailormeasurements

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test

class LogicTest {
    private val s = buildSpec()
    @Test fun oneCustomer() {
        // 40 in x 2.54 = 101.6 cm; chest 42 -> 106.68 -> 106.7; collar 15.5 -> 39.37 -> 39.4; paincha 8 -> 20.32 -> 20.3.
        val o = s.compute(s.defaults())
        assertEquals("Ahmed Raza", o.items[0].second); assertEquals("3", o.items[1].second); assertEquals("None", o.items[2].second); assertEquals("8", o.items[3].second)
        assertEquals(listOf("Length", "40", "101.6"), o.rows[0]); assertEquals(listOf("Chest", "42", "106.7"), o.rows[1])
        assertEquals(listOf("Collar", "15.5", "39.4"), o.rows[5]); assertEquals(listOf("Paincha", "8", "20.3"), o.rows[7])
        assertEquals("Ahmed Raza\nLength: 40 in", o.text!!.lines().take(2).joinToString("\n")); assertEquals(true, o.text!!.endsWith("Order: 2 suits, wash and wear, ban collar"))
    }
    @Test fun centimetres() {
        // 102 cm / 2.54 = 40.157 -> 40.16 in.
        val o = s.compute(mapOf("book" to "Sara: length 102, chest 4", "find" to "sara", "unit" to "Centimetres", "order" to ""))
        assertEquals(listOf("Length", "40.16", "102"), o.rows[0]); assertEquals("Sara: chest 4", o.items[2].second); assertEquals("Sara\nLength: 102 cm\nChest: 4 cm", o.text)
    }
    @Test fun searching() {
        val all = s.compute(s.defaults() + ("find" to ""))
        assertEquals("Showing everyone", all.items[0].second); assertEquals(3, all.rows.size); assertEquals(listOf("Usman (kid)", "26", "28", "25", "13", "12"), all.rows[2])
        val many = s.compute(s.defaults() + ("find" to "a"))
        assertEquals("3 match: Ahmed Raza, Bilal Sheikh, Usman (kid)", many.items[0].second)
        assertEquals("No one named \"Zubair\"", s.compute(s.defaults() + ("find" to "Zubair")).items[0].second)
    }
    @Test fun bad() {
        assertThrows(InputError::class.java) { parseBook("Ahmed length 40") }
        assertThrows(InputError::class.java) { parseBook("Ahmed: length forty") }
        assertThrows(InputError::class.java) { parseBook("Ahmed: length 40, length 41") }
        assertThrows(InputError::class.java) { parseBook("Ahmed: length 400") }
        val e = assertThrows(InputError::class.java) { parseBook("Ali: chest 40\nali: chest 41") }
        assertEquals("Ali is written twice. Add something to tell them apart, like \"Ali (Model Town)\".", e.message)
    }
}
