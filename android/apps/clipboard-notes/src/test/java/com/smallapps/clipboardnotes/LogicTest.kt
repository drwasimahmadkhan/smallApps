package com.smallapps.clipboardnotes

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    private fun run(m: Map<String, String> = emptyMap()) = spec.compute(spec.defaults() + m)

    @Test fun defaults() {
        // "PK36 SCBL 0000 0011 2345 6702" is 24 characters plus 5 spaces = 29, in 6 groups.
        val o = run()
        assertEquals("Snippet 1 of 5" to "Bank IBAN (Standard Chartered)", o.items[0])
        assertEquals("IBAN, check digits OK", o.items[1].second)
        assertEquals("29 characters, 6 words", o.items[2].second)
        assertEquals("PK36 SCBL 0000 0011 2345 6702", o.text)
        assertEquals(listOf("5", "Order 4417 delivered to gate…", "Text", "45", "Order 4417 delivered to gat…"), o.rows[4])
        assertEquals("Text, 2 lines", o.rows[2][2])
    }

    @Test fun ibanCheck() {
        // GB82 WEST 1234 5698 7654 32 is the standard valid example in ISO 13616; changing the last digit breaks the mod-97 check.
        assertTrue(ibanValid("GB82 WEST 1234 5698 7654 32"))
        assertFalse(ibanValid("GB82 WEST 1234 5698 7654 33"))
        assertEquals("IBAN, check digits OK", kind("GB82 WEST 1234 5698 7654 32"))
        // A non-Pakistani code that fails the mod-97 check is not called a wrong IBAN outright.
        assertEquals("Code (if it is an IBAN, its check digits are WRONG)", kind("LP00123456789PK"))
        assertEquals("IBAN, check digits WRONG: re-copy it", kind("PK36SCBL0000001123456703"))
        // A Pakistani IBAN must be 24 characters.
        assertEquals("IBAN, check digits WRONG: re-copy it", kind("PK36SCBL00000011234567020"))
    }

    @Test fun kinds() {
        assertEquals("Pakistani mobile 0321 7654321", kind("+92 321 7654321"))
        assertEquals("CNIC number (format only)", kind("35202-1234567-1"))
        assertEquals("Email address", kind("ali.khan@example.pk"))
        assertEquals("Web link", kind("www.example.com/page"))
        assertEquals("Number or code", kind("482913"))
    }

    @Test fun pickAndSearch() {
        val o = run(mapOf("pick" to "2", "search" to "islamabad"))
        assertEquals("Pakistani mobile 0300 1234567", o.items[1].second)
        assertEquals("1 with \"islamabad\": #3", o.items[3].second)
        assertEquals(1, o.rows.size); assertEquals("Delivery address", o.rows[0][1])
        assertEquals("Nothing has \"zzz\"", run(mapOf("search" to "zzz")).items[3].second)
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { parseSnippets("  \n---\n") }
        val e = assertThrows(InputError::class.java) { parseSnippets("# Wifi\n---\nhello") }
        assertTrue(e.message!!.contains("Wifi"))
        assertThrows(InputError::class.java) { run(mapOf("pick" to "6")) }
        assertThrows(InputError::class.java) { run(mapOf("pick" to "two")) }
        assertThrows(InputError::class.java) { run(mapOf("pick" to "1.5")) }
    }
}
