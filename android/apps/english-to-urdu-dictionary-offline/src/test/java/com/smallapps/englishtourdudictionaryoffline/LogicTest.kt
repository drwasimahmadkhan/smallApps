package com.smallapps.englishtourdudictionaryoffline

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    private fun run(m: Map<String, String> = emptyMap()) = spec.compute(spec.defaults() + m)

    @Test fun defaults() {
        val o = run()
        assertEquals("water" to "پانی (paani)", o.items[0])
        assertEquals("noun", o.items[1].second); assertEquals("1", o.items[2].second); assertEquals("—", o.items[3].second)
        assertEquals(listOf("water", "پانی", "paani", "noun"), o.rows[0])
    }

    @Test fun rankingAndInfinitive() {
        // "to eat" looks up eat; meat and death contain "eat" and come after the exact word, shorter first.
        val o = run(mapOf("word" to "To Eat"))
        assertEquals(listOf("eat", "meat", "death"), o.rows.map { it[0] })
        assertEquals("کھانا (khaana)", o.items[0].second); assertEquals("verb", o.items[1].second)
    }

    @Test fun urduToEnglish() {
        // Kal is both tomorrow and yesterday.
        val o = run(mapOf("word" to "kal", "mode" to "Urdu to English"))
        assertEquals(listOf("tomorrow", "yesterday"), o.rows.take(2).map { it[0] })
        assertTrue(o.items[2].second.contains("(2 exact)"))
        assertEquals("water (پانی)", run(mapOf("word" to "پانی", "mode" to "Urdu to English")).items[0].second)
        assertEquals("fear (ڈر / خوف)", run(mapOf("word" to "khauf", "mode" to "Urdu to English")).items[0].second)
    }

    @Test fun suggestionsMineAndBrowse() {
        // "watr" is one letter away from water (insert e) and from war (delete t).
        val o = run(mapOf("word" to "watr"))
        assertEquals("Not in this dictionary", o.items[0].second); assertEquals("water, war", o.items[3].second)
        val k = run(mapOf("word" to "kite", "mine" to "kite = پتنگ = patang"))
        assertEquals("پتنگ (patang)", k.items[0].second); assertEquals("my word", k.items[1].second)
        val all = run(mapOf("word" to ""))
        assertEquals(WORDS.size, all.rows.size); assertEquals("aeroplane", all.rows[0][0])
        // The built-in list has no repeated English headword.
        assertEquals(WORDS.size, WORDS.map { it.en.lowercase() }.toSet().size)
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { run(mapOf("word" to "w@ter")) }
        assertThrows(InputError::class.java) { run(mapOf("word" to "a".repeat(61))) }
        val e = assertThrows(InputError::class.java) { run(mapOf("mine" to "kite patang")) }
        assertTrue(e.message!!.contains("line 1"))
    }
}
