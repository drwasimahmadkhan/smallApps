package com.smallapps.voicenotes

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Test
import java.time.LocalDateTime

class LogicTest {
    private val list = "2026-12-18 07:05:00, 0:45, Call plumber #home\n" +
        "2026-12-11 20:10:30, 12:05, Lecture notes #uni\n" +
        "2026-12-17 09:30:12, 1:23, Shopping list #Home"
    private val d = buildSpec().defaults() + mapOf("today" to "2026-12-18", "notes" to list)
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().compute(d + m)

    @Test fun summaryWorkedByHand() {
        val o = run()
        // 45 s + 12 min 5 s + 1 min 23 s = 45 + 725 + 83 = 853 s = 14:13.
        assertEquals("3 of 3", o.items[0].second)
        assertEquals("14:13", o.items[1].second)
        // 18 Dec is 0 days back and 17 Dec 1 day; 11 Dec is 7 days back, outside the last 7 days (18th to 12th).
        assertEquals("2", o.items[2].second)
        assertEquals("12:05, Lecture notes #uni", o.items[3].second)
        // 32 kbps: 32,000 / 8 = 4,000 bytes a second, 240,000 a minute, 14.4 MB an hour.
        assertEquals("0.24 MB a minute, about 14 MB an hour", o.items[4].second)
        assertEquals("Tags: #home (2), #uni (1)", o.text)
        assertEquals(listOf("2026-12-18 07:05", "0:45", "Call plumber #home"), o.rows[0])
    }

    @Test fun searchAndSort() {
        // #home matches both home notes whatever the capitals: 45 + 83 = 128 s = 2:08; longest first puts 1:23 on top.
        val o = run(mapOf("search" to "#HOME", "sort" to "Longest first"))
        assertEquals("2 of 3", o.items[0].second); assertEquals("2:08", o.items[1].second)
        assertEquals("Shopping list #Home", o.rows[0][2])
        assertEquals(listOf("Call plumber #home", "Lecture notes #uni", "Shopping list #Home"), run(mapOf("sort" to "By label")).rows.map { it[2] })
        assertEquals("1 of 3", run(mapOf("search" to "lecture 2026-12-11")).items[0].second)
        assertEquals("0 of 3", run(mapOf("search" to "#work")).items[0].second)
        // 128,000 / 8 x 60 = 960,000 bytes a minute; x 60 = 57.6 MB an hour.
        assertEquals("0.96 MB a minute, about 58 MB an hour", run(mapOf("quality" to "Music, high (128 kbps)")).items[4].second)
    }

    @Test fun filesLengthsAndSync() {
        val t = LocalDateTime.of(2026, 12, 17, 9, 30, 12)
        assertEquals("note_20261217_093012.m4a", fileNameFor(t))
        assertEquals(t, timeOfFile("note_20261217_093012.m4a"))
        assertNull(timeOfFile("note_20261332_093012.m4a")); assertNull(timeOfFile("notes.txt"))
        assertEquals("1:23", formatLength(83_400)); assertEquals("1:02:03", formatLength(3_723_000)); assertEquals("0:59", formatLength(59_999))
        assertEquals(3723L, parseLength("1:02:03", "x")); assertEquals(4500L, parseLength("75:00", "x"))
        assertEquals(listOf("#work", "#home"), tagsOf("Ideas #Work #work #home"))
        // The recording from the 15th was deleted; the new one from the 18th gets the next free default label.
        val before = "2026-12-17 09:30:12, 1:23, Shopping #home\n2026-12-15 08:00:00, 0:10, Gone note"
        val after = syncNotes(before, listOf(t to 83_400L, LocalDateTime.of(2026, 12, 18, 7, 5, 0) to 5_000L))
        assertEquals("2026-12-18 07:05:00, 0:05, Note 2\n2026-12-17 09:30:12, 1:23, Shopping #home", after)
        assertEquals("2026-12-18 07:05:00, 0:05, Note 2\n2026-12-17 09:30:12, 1:23, Milk, eggs", relabel(after, t, "  Milk,\n eggs "))
        assertEquals("Note 3", defaultLabel(listOf("Note 2", "Shopping")))
        assertEquals("Voice note 2026-12-17 0930 Milk eggs 2 kg.m4a", shareName(t, "Milk/eggs: 2 kg?"))
        assertEquals("Voice note 2026-12-17 0930.m4a", shareName(t, "???"))
    }

    @Test fun badInputIsRefusedKindly() {
        val e = assertThrows(InputError::class.java) { parseLength("1:60", "Note line 1") }
        assertEquals("Note line 1: 1:60 is not a real length (seconds and minutes go up to 59).", e.message)
        assertThrows(InputError::class.java) { run(mapOf("today" to "2026-12-17")) } // a note dated the 18th
        assertThrows(InputError::class.java) { run(mapOf("notes" to "2026-12-17 09:30:12, 1:23, A\n2026-12-17 09:30:12, 0:10, B")) }
        assertThrows(InputError::class.java) { run(mapOf("notes" to "2026-12-17 25:30:12, 1:23, A")) }
        assertThrows(InputError::class.java) { run(mapOf("notes" to "2026-12-17 09:30, 1:23, A")) }
        assertThrows(InputError::class.java) { cleanLabel("   ") }
        assertThrows(InputError::class.java) { cleanLabel("x".repeat(81)) }
        assertThrows(InputError::class.java) { relabel(list, LocalDateTime.of(2020, 1, 1, 0, 0), "New") }
    }
}
