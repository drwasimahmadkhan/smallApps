package com.smallapps.studytimer

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.LocalDate

class LogicTest {
    private val today = LocalDate.parse("2026-12-16")
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("today" to "2026-12-16") + m) }

    @Test fun defaults() {
        // 10-16 Dec: Maths 90 + 45 + 90 = 225, Chemistry 75 + 35 = 110, Physics 50 + 40 = 90, English 30. Total 455 min = 7 h 35 min,
        // 65 min a day. Maths 225/360 = 62.5% -> 63%; Chemistry 110/90 = 122%, met. Still needed 135 + 150 + 90 = 375 = 6 h 15 min.
        val o = run()
        assertEquals("7 h 35 min", o.items[0].second)
        assertEquals("35 min", o.items[1].second)
        assertEquals("1 h 5 min", o.items[2].second)
        assertEquals("7 days", o.items[3].second)
        assertEquals("Maths (49%)", o.items[4].second)
        assertEquals("6 h 15 min", o.items[5].second)
        assertEquals(listOf("Maths", "3 h 45 min", "3", "6 h", "63%", "2 h 15 min"), o.rows[0])
        assertEquals(listOf("Chemistry", "1 h 50 min", "2", "1 h 30 min", "122%", "Met"), o.rows[1])
        assertEquals(listOf("English", "30 min", "1", "2 h", "25%", "1 h 30 min"), o.rows[3])
    }

    @Test fun shorterWindowScalesTargets() {
        // Last 2 days (15-16 Dec): Maths 90, Physics 40, Chemistry 35. Maths target 6 h x 2/7 = 102.86 -> 103 min.
        val o = run(mapOf("days" to "2"))
        assertEquals("2 h 45 min", o.items[0].second)
        assertEquals(listOf("Maths", "1 h 30 min", "1", "1 h 43 min", "87%", "13 min"), o.rows[0])
        assertEquals(listOf("English", "0 min", "0", "34 min", "0%", "34 min"), o.rows[3])
    }

    @Test fun midnightAndStreak() {
        assertEquals(90, sessionMinutes("23:30-01:00", 1))
        assertEquals(45, sessionMinutes("45 min", 1))
        // Nothing today yet: streak counts back from yesterday (15, 14 Dec) and stops at the gap on 13 Dec.
        val o = run(mapOf("log" to "2026-12-12, Urdu, 30\n2026-12-14, Urdu, 20\n2026-12-15, Urdu, 25", "targets" to ""))
        assertEquals("2 days", o.items[3].second); assertEquals("0 min", o.items[1].second); assertEquals("No targets set", o.items[5].second)
    }

    @Test fun targets() { assertEquals(mapOf("pak studies" to 3.0, "maths" to 6.5), parseTargets("Pak Studies 3, Maths 6.5h")) }

    @Test fun duplicateTargetsRejected() {
        val e = assertThrows(InputError::class.java) { parseTargets("Maths 6, maths 4") }
        assertTrue(e.message!!.contains("listed twice"))
        assertEquals(mapOf("maths" to 6.0), parseTargets("Maths 6"))
    }
    @Test fun bad() {
        assertThrows(InputError::class.java) { parseLog("", today) }
        assertThrows(InputError::class.java) { parseLog("2026-12-17, Maths, 30", today) }
        assertThrows(InputError::class.java) { parseLog("2026-12-15, Maths, 0", today) }
        assertThrows(InputError::class.java) { parseLog("2026-12-15, Maths, 16:00-16:75", today) }
        assertThrows(InputError::class.java) { parseLog("2026-12-15, Maths, 900\n2026-12-15, Physics, 600", today) }
        assertThrows(InputError::class.java) { parseTargets("Maths") }
        val e = assertThrows(InputError::class.java) { parseTargets("Maths -2") }
        assertTrue(e.message!!.contains("Maths"))
    }
}
