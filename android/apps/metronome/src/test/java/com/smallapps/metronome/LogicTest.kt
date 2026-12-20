package com.smallapps.metronome

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + m) }

    @Test fun at120InFourFour() {
        // 60,000 / 120 = 500 ms a beat; a 4/4 bar = 2 s; 32 bars = 64 s = 1:04.
        // Delay times: quarter 500, dotted 750, triplet 333.3; whole 2000; 32nd 62.5, dotted 93.75 -> 93.8, triplet 41.7.
        val o = run()
        assertEquals("500 ms (0.5 s)", o.items[0].second)
        assertEquals("Allegro (roughly 120–167 BPM)", o.items[1].second)
        assertEquals("One bar of 4/4" to "2 s", o.items[2])
        assertEquals("32 bars" to "1:04", o.items[3])
        assertEquals("One a beat, 500 ms apart", o.items[4].second)
        assertEquals(listOf("Whole", "2,000", "3,000", "1,333.3"), o.rows[0])
        assertEquals(listOf("Quarter", "500", "750", "333.3"), o.rows[2])
        assertEquals(listOf("32nd", "62.5", "93.8", "41.7"), o.rows[5])
    }

    @Test fun sixEightAndOtherTempos() {
        // 6/8 counted in eighths at 120: beat 500 ms, so a quarter note is 1000 ms; a bar is 6 × 0.5 = 3 s.
        val o = run(mapOf("beats" to "6", "unit" to "Eighth note (x/8)", "subdiv" to "Triplets (3 a beat)"))
        assertEquals("One bar of 6/8" to "3 s", o.items[2])
        assertEquals(listOf("Quarter", "1,000", "1,500", "666.7"), o.rows[2])
        assertEquals("Triplets: 166.7 ms apart", o.items[4].second) // 500 / 3
        // 100 BPM, 32 bars of 4: 128 × 0.6 s = 76.8 s -> 1:17.
        assertEquals("1:17", run(mapOf("bpm" to "100")).items[3].second)
        assertEquals("Moderato (roughly 108–119 BPM)", tempoName(119.9))
        assertEquals("Larghetto (roughly 60–65 BPM)", tempoName(60.0))
        assertEquals("Grave (below 40 BPM)", tempoName(39.0))
        assertEquals("Prestissimo (200 BPM and up)", tempoName(200.0))
    }

    @Test fun clicksAndAccents() {
        // 4 beats with 2 clicks a beat: clicks 0 (bar), 1 (between), 2 (beat 2), 8 (next bar).
        assertEquals(2, strength(0, 4, 2))
        assertEquals(0, strength(1, 4, 2))
        assertEquals(1, strength(2, 4, 2))
        assertEquals(2, strength(8, 4, 2))
        assertEquals(2, strength(3, 1, 1)) // one beat a bar: every click is a bar
        assertEquals(2000L, clickAt(1000, 3, 1000.0 / 3)) // three triplet clicks of 333.3 ms are exactly 1 s
        assertEquals(MIN_BPM, clampBpm(5)); assertEquals(MAX_BPM, clampBpm(999)); assertEquals(96, clampBpm(96))
    }

    @Test fun tapping() {
        assertEquals(120.0, tapTempo(listOf(0L, 500L, 1000L, 1500L))!!, 1e-9)
        // A 5 s pause starts a new run: 5000, 5600, 6200 -> 600 ms apart = 100 BPM.
        assertEquals(100.0, tapTempo(listOf(0L, 5000L, 5600L, 6200L))!!, 1e-9)
        assertNull(tapTempo(listOf(0L)))
        assertNull(tapTempo(listOf(0L, 3000L)))
        // Only the last 8 taps count: 10 taps 400 ms apart after one slow gap of 1000 ms -> 150 BPM.
        val taps = listOf(0L, 1000L) + (1..9).map { 1000L + it * 400L }
        assertEquals(150.0, tapTempo(taps)!!, 1e-9)
    }

    @Test fun badInputIsRefused() {
        val e = assertThrows(InputError::class.java) { run(mapOf("bpm" to "10")) }
        assertTrue(e.message!!.contains("at least 20"))
        assertThrows(InputError::class.java) { run(mapOf("bpm" to "fast")) }
        assertThrows(InputError::class.java) { run(mapOf("beats" to "0")) }
        assertThrows(InputError::class.java) { run(mapOf("bars" to "1.5")) }
    }
}
