package com.smallapps.notes

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + m) }

    @Test fun defaults() {
        val o = run()
        assertEquals("All 5", o.items[0].second)
        assertEquals("Bills to pay, Shopping, Ideas for Ammi's birthday, Car, Books to read", o.items[1].second)
        // #bills is written twice but in one note, so it counts once.
        assertEquals("#bills (1), #car (1), #family (1), #reading (1), #shopping (1)", o.items[2].second)
        assertEquals("1", o.items[3].second)
        assertEquals(listOf("1 *", "Bills to pay", "#bills"), o.rows[0].take(3))
    }

    @Test fun searching() {
        // "oil" is in Shopping (cooking oil) and Car (Oil changed), whatever the case.
        val oil = run(mapOf("search" to "OIL"))
        assertEquals("2 of 5", oil.items[0].second); assertEquals("Shopping, Car", oil.items[1].second)
        assertEquals("Oil changed at 45,000 km, next change at 50,000 km. Tyres 32…", oil.rows[1][3])
        assertEquals("Shopping", run(mapOf("search" to "oil -#car")).items[1].second)
        assertEquals("Ideas for Ammi's birthday", run(mapOf("search" to "\"family dinner\"")).items[1].second)
        assertEquals("None of 5", run(mapOf("search" to "\"dinner family\"")).items[0].second)
        assertEquals("Bills to pay", run(mapOf("search" to "#BILLS 22nd")).items[1].second)
        assertEquals("Shopping, Ideas for Ammi's birthday, Car", run(mapOf("search" to "-#bills -#reading", "sort" to "As written")).items[1].second)
    }

    @Test fun parsingAndOrder() {
        val n = parseNotes("Milk\nbuy 2 litres\n\n\n* Keys\nspare key with Uncle Rashid #home\n   \nTo do")
        assertEquals(3, n.size); assertTrue(n[1].pinned); assertEquals("Keys", n[1].title); assertEquals(listOf("home"), n[1].tags)
        assertEquals("", n[2].body); assertEquals(4, n[0].words)
        assertFalse(Note(1, "C# notes", "price#1 and #2026plan", false).tags.contains("1"))
        assertEquals(listOf("2026plan"), Note(1, "C# notes", "price#1 and #2026plan", false).tags)
        val o = run(mapOf("notes" to "b\none two three\n\na\none", "sort" to "Title A to Z", "full" to "true"))
        assertEquals("a, b", o.items[1].second); assertEquals("a\none\n\nb\none two three", o.text)
        assertEquals("b, a", run(mapOf("notes" to "a\none\n\nb\none two three", "sort" to "Longest first")).items[1].second)
        assertEquals("6 in the matching notes", o.items[4].second)
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { parseNotes("") }
        assertThrows(InputError::class.java) { parseNotes("   \n\n  ") }
        assertThrows(InputError::class.java) { parseNotes("*\nno title") }
        assertThrows(InputError::class.java) { parseNotes("x".repeat(200_001)) }
        val e = assertThrows(InputError::class.java) { run(mapOf("search" to "\"family dinner")) }
        assertEquals("A quote mark is not closed. Put a phrase in two quote marks, like \"family dinner\".", e.message)
    }
}
