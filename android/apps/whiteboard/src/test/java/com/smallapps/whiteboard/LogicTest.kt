package com.smallapps.whiteboard

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("date" to "2026-12-17") + m) }

    @Test fun meetingNotes() {
        // Tasks: Book hall (done), Send quotation, Fix printer, Collect sizes (open) -> 1 of 4. Two plain points.
        // Words: 6 + 7 + 6 + 5 + 6 + 6 = 36.
        val o = run()
        assertEquals("1 of 4", o.items[0].second)
        assertEquals("Send quotation to Ali Traders @Usman; Fix the office printer @Bilal; Collect uniform sizes from staff @Sara", o.items[1].second)
        assertEquals("2", o.items[2].second)
        assertEquals("6 lines, 36 words", o.items[3].second)
        val lines = o.text!!.lines()
        assertEquals("Team meeting — Thursday, 17 December 2026", lines[0])
        assertEquals("2. [x] Book hall for the annual dinner @Sara", lines[3])
        assertEquals("Tasks: 1 of 4 done", lines.last())
        assertEquals(listOf(listOf("Sara", "1", "1"), listOf("Usman", "1", "0"), listOf("Bilal", "1", "0")), o.rows)
    }

    @Test fun stylesAndMarks() {
        val notes = "[X] Paid electricity bill\n[] Buy milk @ami\n* Gas bill due 20th"
        val b = run(mapOf("notes" to notes, "style" to "Bullets", "title" to "Home"))
        assertEquals("Home — Thursday, 17 December 2026\n\n• [x] Paid electricity bill\n• [ ] Buy milk @ami\n• Gas bill due 20th\n\nTasks: 1 of 2 done", b.text)
        val p = run(mapOf("notes" to "- Only a point", "style" to "Plain lines", "date" to ""))
        assertEquals("Team meeting\n\nOnly a point", p.text)
        assertEquals("No tasks (start a line with [ ] to add one)", p.items[0].second)
        assertTrue(p.columns.isEmpty())
        // An e-mail address is not a person; "@Ali." keeps the name without the full stop.
        assertEquals(listOf("Ali"), parseNotes("[ ] Mail ali@gmail.com the bill @Ali.")[0].people)
    }

    @Test fun simplifyingStrokes() {
        // A straight line with a small wobble keeps only its ends.
        assertEquals(listOf(0 to 0, 30 to 0), simplify(listOf(0 to 0, 10 to 1, 20 to 0, 30 to 0), 5.0))
        // An L: from (0,0) to (20,20) the corner (20,0) is farthest (20/√2 = 14.1), so it stays; the rest are on straight lines.
        assertEquals(listOf(0 to 0, 20 to 0, 20 to 20), simplify(listOf(0 to 0, 10 to 0, 20 to 0, 20 to 10, 20 to 20), 1.0))
        assertEquals(10.0, distance(10 to 10, 0 to 0, 20 to 0), 1e-9)
        assertEquals(5.0, distance(3 to 4, 0 to 0, 0 to 0), 1e-9) // both ends the same point
        val s = smooth(listOf(0f to 0f, 2f to 0f, 2f to 2f))
        assertEquals(listOf((0f to 0f) to (1f to 0f), (2f to 0f) to (2f to 1f), (2f to 2f) to (2f to 2f)), s)
    }

    @Test fun savingTheBoard() {
        val board = listOf(Stroke(0, 80, listOf(0 to 0, 5000 to 2500)), Stroke(4, 600, listOf(100 to 100, 200 to 300, 400 to 900)))
        val text = encode(board)
        assertEquals("0 80 0 0 5000 2500\n4 600 100 100 200 300 400 900", text)
        assertEquals(board, decode(text))
        assertTrue(decode("").isEmpty())
    }

    @Test fun badInputIsRefused() {
        val e = assertThrows(InputError::class.java) { run(mapOf("notes" to "")) }
        assertTrue(e.message!!.contains("at least one line"))
        assertThrows(InputError::class.java) { run(mapOf("notes" to "[ ]")) }
        assertThrows(InputError::class.java) { run(mapOf("date" to "17/12/2026")) }
        assertThrows(InputError::class.java) { decode("1 30 5") }
        assertThrows(InputError::class.java) { decode("9 30 0 0 1 1") }
        assertThrows(InputError::class.java) { decode("0 30 0 zero 1 1") }
    }

    @Test fun aStrokeDrawnBackOverItselfKeepsItsLength() {
        // Right to 1000 and back to 50 along one line: the turn at 1000 must stay, or the line shrinks to 50 long.
        assertEquals(listOf(0 to 0, 1000 to 0, 50 to 0), simplify(listOf(0 to 0, 500 to 0, 1000 to 0, 400 to 0, 50 to 0), 15.0))
        // Past the end of the piece from (0,0) to (20,0) the distance is to its end: from (23,4) that is 3-4-5, so 5.
        assertEquals(5.0, distance(23 to 4, 0 to 0, 20 to 0), 1e-9)
        assertEquals(5.0, distance(-3 to 4, 0 to 0, 20 to 0), 1e-9)
    }
}
