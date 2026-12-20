package com.smallapps.sciencefacts

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.LocalDate

class LogicTest {
    private val spec = buildSpec()
    private fun run(m: Map<String, String> = emptyMap()) = spec.compute(spec.defaults() + ("date" to "2026-12-16") + m)

    @Test fun listIsMixedByTopic() {
        // 10 space + 9 earth + 10 body + 10 animals + 6 plants + 8 physics + 8 chemistry + 6 scientists = 67.
        assertEquals(67, ALL.size)
        assertEquals(67, ALL.map { it.text }.toSet().size)
        assertEquals(listOf("Space", "Earth and weather", "Human body"), ALL.take(3).map { it.topic })
        assertEquals("Space", ALL[8].topic) // the second space fact comes after one of each of the 8 topics
    }

    @Test fun factOfTheDay() {
        // 2026-12-16 is day 20,803 after 1970-01-01 (56 years with 14 leap days = 20,454, plus 349 days into 2026).
        assertEquals(20803L, LocalDate.parse("2026-12-16").toEpochDay())
        // 20,803 mod 67 = 33: the fifth round of topics (32-39), second topic, so the fifth earth fact.
        val o = run()
        assertEquals(BY_TOPIC[1][4].text, o.items[0].second)
        assertTrue(o.items[0].second.startsWith("Seasons come from the tilt"))
        assertEquals("Fact for Wednesday, 16 December 2026", o.items[0].first)
        assertEquals("34 of 67", o.items[3].second)
        assertEquals(7, o.rows.size)
        assertEquals("2026-12-17", o.rows[0][0])
        // Animals only: 20,803 mod 10 = 3 -> the fourth animal fact; the next day is the fifth.
        val a = run(mapOf("topic" to "Animals"))
        assertTrue(a.items[0].second.contains("Indus river dolphin"))
        assertEquals("4 of 10 in Animals", a.items[3].second)
        assertTrue(a.rows[0][2].contains("markhor"))
    }

    @Test fun search() {
        // K2, Indus dolphin, markhor, deodar, Abdus Salam and al-Biruni mention Pakistan.
        val o = run(mapOf("search" to "pakistan"))
        assertEquals("6", o.items[4].second)
        assertEquals(6, o.rows.size)
        assertEquals("None. Try another word.", run(mapOf("search" to "unicorn")).items[4].second)
        assertEquals(0, factIndex(LocalDate.parse("1970-01-01"), 67))
        assertEquals(66, factIndex(LocalDate.parse("1969-12-31"), 67)) // days before 1970 still pick a real fact
    }

    @Test fun badInput() {
        assertThrows(InputError::class.java) { run(mapOf("date" to "16-12-2026")) }
        assertThrows(InputError::class.java) { run(mapOf("date" to "2026-02-30")) }
        val e = assertThrows(InputError::class.java) { run(mapOf("days" to "0")) }
        assertTrue(e.message!!.contains("Days to show"))
        assertThrows(InputError::class.java) { run(mapOf("days" to "seven")) }
        assertThrows(InputError::class.java) { run(mapOf("search" to "x".repeat(41))) }
    }
}
