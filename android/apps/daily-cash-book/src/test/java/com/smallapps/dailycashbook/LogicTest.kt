package com.smallapps.dailycashbook

import com.smallapps.common.InputError
import com.smallapps.common.Rows
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val s = buildSpec()
    @Test fun defaults() {
        // In 8,400 + 12,650 + 3,000 = 24,050; out 3,500 + 600 + 2,000 = 6,100; 15,000 + 24,050 - 6,100 = 32,950; counted 32,900 -> 50 short
        val o = s.compute(s.defaults())
        assertEquals("32,950", o.items[0].second); assertEquals("24,050", o.items[1].second); assertEquals("6,100", o.items[2].second)
        assertEquals("+17,950", o.items[3].second); assertEquals("supplier Ahmed (3,500)", o.items[4].second)
        assertEquals("50 short", o.items[5].second); assertEquals(listOf("supplier Ahmed", "", "3,500", "19,900"), o.rows[1])
    }
    @Test fun matches() { assertEquals("Matches", s.compute(s.defaults() + ("counted" to "32950")).items[5].second); assertEquals("100 extra in drawer", s.compute(s.defaults() + ("counted" to "33050")).items[5].second) }
    @Test fun noCount() { assertEquals(5, s.compute(s.defaults() + ("counted" to "")).items.size); assertEquals("None", s.compute(s.defaults() + ("list" to "in, 100")).items[4].second) }
    @Test fun negative() {
        val o = s.compute(mapOf("opening" to "100", "list" to "out, 500, rent\nin, 1000, sales", "counted" to ""))
        assertEquals("600", o.items[0].second); assertEquals("+500", o.items[3].second); assertTrue(o.note.startsWith("The balance goes below zero at line 1"))
        assertEquals("−400", s.compute(mapOf("opening" to "1000", "list" to "out, 400", "counted" to "")).items[3].second)
    }
    @Test fun groupedAmounts() {
        // "8,400" is eight thousand four hundred, not 8 with a note "400"; 1,000 + 8,400 - 2,500 = 6,900.
        assertEquals(listOf("in", "8,400", "counter sales", "evening"), Rows.fields("in, 8,400, counter sales, evening"))
        val o = s.compute(mapOf("opening" to "1,000", "list" to "in, 8,400, sales, evening\nout,2,500,rent", "counted" to ""))
        assertEquals("6,900", o.items[0].second); assertEquals("rent (2,500)", o.items[4].second)
        assertEquals(listOf("sales, evening", "8,400", "", "9,400"), o.rows[0])
    }
    @Test fun bad() {
        assertThrows(InputError::class.java) { s.compute(s.defaults() + ("list" to "plus, 5")) }
        assertThrows(InputError::class.java) { s.compute(s.defaults() + ("list" to "in")) }
        assertThrows(InputError::class.java) { s.compute(s.defaults() + ("list" to "out, -5")) }
        assertThrows(InputError::class.java) { s.compute(s.defaults() + ("counted" to "lots")) }
        val e = assertThrows(InputError::class.java) { s.compute(s.defaults() + ("list" to "in, 8,40, sales")) }
        assertTrue(e.message!!.contains("Commas"))
    }
}
