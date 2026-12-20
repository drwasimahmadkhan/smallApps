package com.smallapps.learnarabicletters

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    private fun run(m: Map<String, String> = emptyMap()) = spec.compute(spec.defaults() + m)
    private fun letter(c: Char) = LETTERS.first { it.ch == c }

    @Test fun alphabetFacts() {
        // Standard counts: 28 letters, 14 sun and 14 moon, 6 that never join (ا د ذ ر ز و), 7 full-mouth letters (خ ص ض غ ط ق ظ).
        assertEquals(28, LETTERS.size)
        assertEquals("ا ب ت ث ج ح خ د ذ ر ز س ش ص ض ط ظ ع غ ف ق ك ل م ن ه و ي", LETTERS.joinToString(" ") { it.ch.toString() })
        assertEquals("ت ث د ذ ر ز س ش ص ض ط ظ ل ن", LETTERS.filter { it.sun }.joinToString(" ") { it.ch.toString() })
        assertEquals("ا د ذ ر ز و", LETTERS.filter { !it.joins }.joinToString(" ") { it.ch.toString() })
        assertEquals(setOf('خ', 'ص', 'ض', 'غ', 'ط', 'ق', 'ظ'), LETTERS.filter { it.heavy }.map { it.ch }.toSet())
    }

    @Test fun shapesAndVowels() {
        assertEquals(listOf("ب", "بـ", "ـبـ", "ـب"), forms(letter('ب')))
        assertEquals(listOf("د", "د", "ـد", "ـد"), forms(letter('د'))) // dal never joins forward
        assertEquals("بَ ba  بِ bi  بُ bu", withVowels(letter('ب')))
        assertEquals("أَ a  إِ i  أُ u", withVowels(letter('ا')))
        val o = run(mapOf("group" to GROUPS[3]))
        assertEquals("6: ا د ذ ر ز و", o.items[0].second)
        assertEquals("4 sun, 2 moon", o.items[1].second) // ا and و are moon letters
        assertEquals(listOf("2", "ب", "باء bāʾ", "b: b as in ball", "ب  بـ  ـبـ  ـب", "بَ ba  بِ bi  بُ bu", "Moon"), run().rows[1])
        assertEquals("28: " + LETTERS.joinToString(" ") { it.ch.toString() }, run().items[0].second)
    }

    @Test fun quizChecking() {
        assertEquals("jim", normName("Jeem")); assertEquals("qaf", normName("Qaaf")); assertEquals("chotihe", normName("chhoti he"))
        val jim = Q("", letter('ج')); val tha = Q("", letter('ث')); val kaf = Q("", letter('ك'))
        assertEquals(true, check(1, jim, "Jeem"))
        assertEquals(true, check(1, tha, "se"))          // Urdu name
        assertEquals(true, check(1, kaf, "ک"))           // Urdu keyboard kaf
        assertEquals(false, check(1, kaf, "qaf"))
        assertNull(check(1, kaf, "7"))
        assertEquals(true, check(2, Q("", letter('ش')), "s")); assertEquals(false, check(2, Q("", letter('ب')), "sun"))
        assertEquals(true, check(3, Q("", letter('و')), "n"))
        // Every sun letter is a sun letter, whatever order the round picks.
        val o = run(mapOf("game" to GAMES[2], "group" to GROUPS[1], "answers" to "s s s m", "reveal" to "true"))
        assertEquals("3 of 5 ⭐⭐⭐☆☆", o.items[0].second)
        assertEquals("4 of 5", o.items[1].second)
        assertEquals(listOf("Right!", "Right!", "Right!", "Try again", "—"), o.rows.map { it[3] })
        assertEquals("Sun", o.rows[3][4])
        val n = run(mapOf("game" to GAMES[1], "from" to "2", "to" to "2", "answers" to "ba, be, ب, Baa, ta"))
        assertEquals("4 of 5 ⭐⭐⭐⭐☆", n.items[0].second)
    }

    @Test fun badInput() {
        assertThrows(InputError::class.java) { run(mapOf("from" to "0")) }
        assertThrows(InputError::class.java) { run(mapOf("to" to "29")) }
        val e = assertThrows(InputError::class.java) { run(mapOf("from" to "20", "to" to "3")) }
        assertTrue(e.message!!.contains("after From"))
        assertThrows(InputError::class.java) { run(mapOf("group" to GROUPS[3], "from" to "12", "to" to "26")) } // none of these 15 is a non-joiner
        val a = assertThrows(InputError::class.java) { run(mapOf("game" to GAMES[2], "answers" to "s x")) }
        assertTrue(a.message!!.contains("Answer 2"))
        assertThrows(InputError::class.java) { run(mapOf("game" to GAMES[1], "answers" to "12")) }
        assertFalse(LETTERS.any { it.names.isEmpty() })
    }
}
