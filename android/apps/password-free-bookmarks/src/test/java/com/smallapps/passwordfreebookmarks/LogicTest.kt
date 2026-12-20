package com.smallapps.passwordfreebookmarks

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertThrows
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + m) }

    @Test fun defaults() {
        // Tags: government on FBR, NADRA, IRIS (3); news on both Dawn lines, shopping on PakWheels and Daraz, tax on FBR and IRIS (2 each).
        // https://www.dawn.com and https://dawn.com/ are the same page.
        val o = run()
        assertEquals("8", o.items[0].second)
        assertEquals("government (3), news (2), shopping (2), tax (2), cars (1), id (1), pakistan (1), recipes (1), video (1)", o.items[1].second)
        assertEquals("dawn.com (2)", o.items[2].second)
        assertEquals("lines 1 and 8: dawn.com", o.items[3].second)
        assertEquals("0", o.items[4].second)
        assertEquals(listOf("Daraz", "daraz.pk", "shopping", "https://www.daraz.pk"), o.rows[6])
    }

    @Test fun filters() {
        val tax = run(mapOf("search" to "TAX"))
        assertEquals("2 of 8", tax.items[0].second)
        assertEquals("https://fbr.gov.pk/\nhttps://iris.fbr.gov.pk", tax.text)
        val gov = run(mapOf("tag" to "#Government", "sort" to "By site"))
        assertEquals(listOf("FBR, tax filing", "IRIS tax return portal", "NADRA"), gov.rows.map { it[0] })
        assertEquals(listOf("Chicken karahi recipe", "Daraz", "Dawn"), run(mapOf("sort" to "Title A to Z")).rows.take(3).map { it[0] })
        assertEquals("No link matches.", run(mapOf("search" to "cricket")).text)
    }

    @Test fun sameOrDifferentPage() {
        val b = parseBookmarks("http://Example.com/a/#top\nhttps://www.example.com/a\nhttps://example.com/a?x=1\nexample.com:8080/a")
        assertEquals(b[0].key, b[1].key)
        assertNotEquals(b[0].key, b[2].key); assertNotEquals(b[0].key, b[3].key)
        assertEquals("example.com", b[0].title); assertEquals("https://example.com:8080/a", b[3].url)
        assertEquals("None", run(mapOf("links" to "https://a.com\nhttps://b.com")).items[3].second)
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { parseBookmarks("") }
        assertThrows(InputError::class.java) { parseBookmarks("not a link") }
        assertThrows(InputError::class.java) { parseBookmarks("https://dawn") }
        assertThrows(InputError::class.java) { parseBookmarks("ftp://files.example.com") }
        assertThrows(InputError::class.java) { parseBookmarks("javascript:alert(1)") }
        assertThrows(InputError::class.java) { parseBookmarks("https://ali:secret@example.com") }
        assertThrows(InputError::class.java) { parseBookmarks("https://bank.example.com/#access_token=abc") }
        assertThrows(InputError::class.java) { parseBookmarks("https://example.com:99999/") }
        assertThrows(InputError::class.java) { parseBookmarks("http://192.168.300.1/") }
        assertThrows(InputError::class.java) { run(mapOf("tag" to "sports")) }
        val e = assertThrows(InputError::class.java) { parseBookmarks("https://dawn.com\nhttps://site.pk/login?user=ali&password=1234") }
        assertEquals("Line 2: this link carries a password, PIN or token (password=). Remove that part: this app keeps links, never passwords.", e.message)
    }
}
