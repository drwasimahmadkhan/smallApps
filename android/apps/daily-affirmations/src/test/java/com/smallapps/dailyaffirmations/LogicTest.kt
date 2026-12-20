package com.smallapps.dailyaffirmations

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    private fun run(m: Map<String, String> = emptyMap()) = spec.compute(spec.defaults() + ("date" to "2026-12-16") + m)

    @Test fun todaysReminders() {
        assertEquals(56, ALL.size)
        assertEquals(56, ALL.toSet().size)
        // Epoch day 20,803 x 3 reminders = 62,409; 62,409 mod 56 = 25. Item 25 of the mixed list is theme 25 mod 7 = 4 (Calm),
        // its 4th line (25 div 7 = 3); then Gratitude and Family, 4th lines too.
        val o = run()
        assertEquals(listOf("08:00", "I let go of what I cannot control."), o.rows[0])
        assertEquals(listOf("15:00", "I find something to appreciate even on a hard day."), o.rows[1])
        assertEquals(listOf("22:00", "I make time for the people who matter to me."), o.rows[2])
        assertEquals("3 a day, about every 7 h (08:00 to 22:00)", o.items[1].second) // 840 min / 2 gaps = 420 min
        assertEquals("56, a full round takes 19 days", o.items[2].second) // 56 / 3 = 18.7, so 19 days
        // Tomorrow: 20,804 x 3 = 62,412, mod 56 = 28 -> Self-worth, 5th line.
        assertEquals("I am allowed to take up space and share my ideas.", o.items[3].second)
        assertTrue(o.text!!.startsWith("Today (Wednesday, 16 December 2026):\n08:00  I let go"))
    }

    @Test fun timesSpreadEvenly() {
        assertEquals(listOf(480, 760, 1040, 1320), times(480, 1320, 4)) // 08:00, 12:40, 17:20, 22:00: 280 minutes apart
        assertEquals(listOf(600), times(600, 600, 1))
        assertEquals(listOf(540, 541, 541), times(540, 541, 3)) // half a minute rounds up
        assertEquals(510, parseTime("8:30", "x"))
        assertEquals("1 a day at 07:15", run(mapOf("count" to "1", "from" to "07:15", "to" to "06:00")).items[1].second)
        assertEquals("4 a day, about every 4 h 40 min (08:00 to 22:00)", run(mapOf("count" to "4")).items[1].second) // 840 min / 3 gaps = 280 min
        assertEquals("45 min", span(45))
    }

    @Test fun themesAndOwnList() {
        // Studies only (8): 62,409 mod 8 = 1, so lines 2, 3 and 4.
        val s = run(mapOf("theme" to "Studies"))
        assertEquals("Every page I read today makes me stronger.", s.rows[0][1])
        assertEquals("I ask questions when I do not understand, and that is smart.", s.rows[2][1])
        // Two own reminders, three a day: 62,409 is odd -> 2nd, 1st, 2nd.
        val own = run(mapOf("use" to "My own"))
        assertEquals(listOf("I am patient with myself today.", "I can do hard things.", "I am patient with myself today."), own.rows.map { it[1] })
        assertEquals("2 (fewer than a day's reminders, so some repeat today)", own.items[2].second)
        assertEquals(listOf("A", "b"), parseOwn("- A\n\nb\na"))
        assertEquals("58, a full round takes 20 days", run(mapOf("use" to "Both")).items[2].second) // 56 + 2 = 58; 58 / 3 = 19.3
    }

    @Test fun badInput() {
        assertThrows(InputError::class.java) { run(mapOf("from" to "8am")) }
        assertThrows(InputError::class.java) { run(mapOf("to" to "24:00")) }
        val e = assertThrows(InputError::class.java) { run(mapOf("from" to "22:00", "to" to "08:00")) }
        assertTrue(e.message!!.contains("later than the first"))
        assertThrows(InputError::class.java) { run(mapOf("count" to "12", "from" to "08:00", "to" to "09:00")) } // 5 minutes apart
        assertThrows(InputError::class.java) { run(mapOf("count" to "0")) }
        assertThrows(InputError::class.java) { run(mapOf("count" to "2.5")) }
        assertThrows(InputError::class.java) { run(mapOf("use" to "My own", "own" to "")) }
    }
}
