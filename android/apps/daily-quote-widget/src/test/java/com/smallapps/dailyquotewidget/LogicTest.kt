package com.smallapps.dailyquotewidget

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.LocalDate

class LogicTest {
    private val spec = buildSpec()
    private fun run(m: Map<String, String> = emptyMap()) = spec.compute(spec.defaults() + ("date" to "2026-12-16") + m)

    @Test fun quoteOfTheDay() {
        // 2026-12-16 is epoch day 20,803. 23 built-in quotes: 20,803 = 23 x 904 + 11, so the 12th quote (Mandela).
        assertEquals(23, BUILT_IN.size)
        val o = run()
        assertEquals("Quote for Wednesday, 16 December 2026", o.items[0].first)
        assertTrue(o.items[0].second.startsWith("“I learned that courage"))
        assertEquals("Nelson Mandela", o.items[1].second)
        assertEquals("Long Walk to Freedom, 1994", o.items[2].second)
        // The next day is the 13th quote, Steve Jobs.
        assertEquals("“Your time is limited, so don't waste it living someone else's life.” — Steve Jobs", o.items[3].second)
        assertEquals(listOf("2026-12-17", "Your time is limited, so don't waste it living someone else's life.", "Steve Jobs"), o.rows[0])
        assertEquals(7, o.rows.size)
        assertEquals("23", o.items[4].second)
    }

    @Test fun moodsAndOwnQuotes() {
        // 4 Qur'an verses: 20,803 mod 4 = 3, the fourth (20:114).
        val f = run(mapOf("mood" to "Faith (Qur'an)"))
        assertEquals("Qur'an 20:114", f.items[1].second)
        assertEquals("4 (some repeat within 8 days)", f.items[4].second)
        // Own list of 2: 20,803 is odd, so the second line.
        val own = run(mapOf("from" to "My own quotes"))
        assertEquals("“A little progress each day adds up.”", own.items[0].second)
        assertEquals("Your own list", own.items[2].second)
        assertEquals("Ready to share:\n“A little progress each day adds up.” — My class teacher", own.text)
        // Both: 23 + 2 = 25 quotes, 20,803 mod 25 = 3, the 4th built-in quote (Einstein, imagination).
        assertEquals("Albert Einstein", run(mapOf("from" to "Both")).items[1].second)
        assertEquals(listOf("Be kind", "Me"), parseOwn("\"Be kind\" | Me").map { it.text } + parseOwn("x | Me").map { it.by })
        assertEquals(0, pick(BUILT_IN, LocalDate.parse("1970-01-01")))
        assertEquals(22, pick(BUILT_IN, LocalDate.parse("1969-12-31")))
    }

    @Test fun builtInModeIgnoresABrokenOwnList() {
        val o = run(mapOf("own" to "no bar here"))
        assertEquals("Nelson Mandela", o.items[1].second)
    }

    @Test fun badInput() {
        val e = assertThrows(InputError::class.java) { run(mapOf("from" to "My own quotes", "own" to "no bar here")) }
        assertTrue(e.message!!.contains("Line 1"))
        assertThrows(InputError::class.java) { run(mapOf("from" to "My own quotes", "own" to "")) }
        assertThrows(InputError::class.java) { run(mapOf("from" to "Both", "own" to "quote | ")) }
        assertThrows(InputError::class.java) { run(mapOf("date" to "2026-13-01")) }
        assertThrows(InputError::class.java) { run(mapOf("days" to "0")) }
        assertThrows(InputError::class.java) { run(mapOf("days" to "7 days")) }
    }
}
