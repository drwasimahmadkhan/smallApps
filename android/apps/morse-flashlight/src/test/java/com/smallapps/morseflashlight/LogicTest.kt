package com.smallapps.morseflashlight

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + m) }

    @Test fun parisIsFiftyUnits() {
        // The standard word PARIS plus its word gap: .--. .- .-. .. ... = 31 units of signals and inner gaps,
        // 4 letter gaps of 3 and a word gap of 7 = 50 units. At 10 WPM a unit is 1,200 / 10 = 120 ms.
        assertEquals(50L, totalMs(timeline(lettersOf("paris"), 1)))
        assertEquals(120L, unitMs(10.0))
        assertEquals(200L, unitMs(6.0))
        val sos = timeline(lettersOf("SOS"), 100)
        // S = dot, gap, dot, gap, dot, then a 3-unit letter gap; the last S ends with the 7-unit word gap.
        assertEquals(Step(true, 100, 0), sos[0])
        assertEquals(Step(false, 300, 0), sos[5])
        assertEquals(Step(true, 300, 1), sos[6])
        assertEquals(Step(false, 700, 2), sos.last())
        // S and its letter gap take 800 ms; the first dash 800 to 1,100, a gap to 1,200, so 1,200 starts the second dash.
        assertEquals(Position(8, true, 300), positionAt(sos, 1200))
    }

    @Test fun encodesAndDecodesTheItuTable() {
        assertEquals("... --- ...", codeOf(lettersOf("sos")))
        assertEquals(".... .. / - .... . .-. .", codeOf(lettersOf("  Hi   there ")))
        assertEquals(".---- ..--- ----- / .--.-. / -..-. / .-.-.-", codeOf(lettersOf("120 @ / .")))
        assertEquals("SOS", decode("... --- ..."))
        assertEquals("HI THERE", decode(".... ..  /  - .... . .-. ."))
        assertEquals("CQ DE AP2", decode("-.-. --.- / -.. . / .- .--. ..---"))
    }

    @Test fun defaultMessageByHand() {
        // HELP 37 units, AT 11, CAMP 43, 3 13, plus 3 word gaps of 7 = 125 units; at 6 WPM (200 ms) = 25 s.
        val o = run()
        assertEquals(".... . .-.. .--. / .- - / -.-. .- -- .--. / ...--", o.items[0].second)
        assertEquals("HELP AT CAMP 3", o.items[1].second)
        assertEquals("200 ms", o.items[2].second)
        assertEquals("25 s (125 units)", o.items[3].second)
        // Three sends with two 7-unit gaps: 75 s + 2 × 1.4 s = 77.8 s. Light on 61 of 125 units = 49%.
        assertEquals("77.8 s", o.items[4].second)
        assertEquals("49% of each send", o.items[5].second)
        assertEquals(listOf("H", "· · · ·", "7"), o.rows[0])
        assertEquals(listOf("3", "· · · − −", "13"), o.rows.last())
        // Typing Morse instead: it is read back and timed the same way.
        val c = run(mapOf("mode" to Mode.CODE.label, "text" to "... --- ...", "repeat" to "1", "wpm" to "12"))
        assertEquals("SOS", c.items[1].second)
        assertEquals("2.7 s (27 units)", c.items[3].second) // S 5 + gap 3 + O 11 + gap 3 + S 5 = 27 units at 100 ms (1,200 / 12)
    }

    @Test fun badInputIsRefused() {
        val e = assertThrows(InputError::class.java) { run(mapOf("text" to "Help!")) }
        assertTrue(e.message!!.contains("\"!\" (character 5)"))
        assertThrows(InputError::class.java) { run(mapOf("text" to "   ")) }
        assertThrows(InputError::class.java) { run(mapOf("text" to "A".repeat(201))) }
        assertThrows(InputError::class.java) { run(mapOf("mode" to Mode.CODE.label, "text" to "... ---- ...")) }
        assertThrows(InputError::class.java) { run(mapOf("mode" to Mode.CODE.label, "text" to "SOS")) }
        assertThrows(InputError::class.java) { run(mapOf("wpm" to "0")) }
        assertThrows(InputError::class.java) { run(mapOf("wpm" to "30")) }
        assertThrows(InputError::class.java) { run(mapOf("repeat" to "2.5")) }
    }
}
