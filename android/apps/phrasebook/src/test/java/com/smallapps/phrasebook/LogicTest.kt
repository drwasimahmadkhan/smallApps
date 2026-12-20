package com.smallapps.phrasebook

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
        assertEquals("#1 Hello (peace be upon you)" to "السلام عليكم", o.items[0])
        assertEquals("as-salaamu alaykum", o.items[1].second)
        assertEquals("41 of 41", o.items[2].second)
        assertEquals(listOf("31", "How much is this?", "بكم هذا؟", "bikam haadha?"), o.rows[30])
    }

    @Test fun urduTopic() {
        val o = run(mapOf("lang" to "Urdu (Pakistan)", "cat" to "Shopping", "show" to "3"))
        assertEquals(4, o.rows.size)
        assertEquals(listOf("31", "How much is this?", "یہ کتنے کا ہے؟", "Yeh kitne ka hai?"), o.rows[0])
        assertEquals("#3 Thank you" to "شکریہ", o.items[0]); assertEquals("Shukriya", o.items[1].second)
    }

    @Test fun searchAndMine() {
        // "Where" is in phrases 13, 14, 22, 39 and 40.
        assertEquals(listOf("13", "14", "22", "39", "40"), run(mapOf("search" to "where")).rows.map { it[0] })
        val o = run(mapOf("mine" to "Fresh juice = عصير طازج = aseer taazaj", "cat" to "My phrases", "show" to "42"))
        assertEquals(listOf(listOf("42", "Fresh juice", "عصير طازج", "aseer taazaj")), o.rows)
        assertEquals("1 of 42 (1 of your own)", o.items[2].second); assertEquals("aseer taazaj", o.items[1].second)
        // Every built-in phrase has both languages filled in.
        assertTrue(PHRASES.all { it.ur.isNotBlank() && it.urSay.isNotBlank() && it.ar.isNotBlank() && it.arSay.isNotBlank() })
    }

    @Test fun bad() {
        val e = assertThrows(InputError::class.java) { run(mapOf("mine" to "Fresh juice")) }
        assertTrue(e.message!!.contains("line 1"))
        assertThrows(InputError::class.java) { run(mapOf("show" to "0")) }
        assertThrows(InputError::class.java) { run(mapOf("show" to "99")) }
        assertThrows(InputError::class.java) { run(mapOf("search" to "zzz")) }
        assertThrows(InputError::class.java) { run(mapOf("cat" to "My phrases")) }
    }
}
