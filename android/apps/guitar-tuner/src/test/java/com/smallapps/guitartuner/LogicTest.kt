package com.smallapps.guitartuner

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test
import java.util.Random
import kotlin.math.PI
import kotlin.math.sin

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + m) }

    /** 4,096 samples (93 ms at 44,100 Hz) of a tone: a fundamental at [hz] and harmonics with the given peaks (of 32,767). */
    private fun tone(hz: Double, vararg peaks: Double) = ShortArray(4096) { i ->
        var v = 0.0
        peaks.forEachIndexed { k, a -> v += a * sin(2 * PI * hz * (k + 1) * i / 44100) }
        Math.round(v).toShort()
    }

    @Test fun equalTemperamentByHand() {
        // A4 = 440 Hz; each semitone is ×2^(1/12). E2 is 29 semitones below: 440 × 2^(−29/12) = 82.41 Hz.
        assertEquals(82.41, freqOf(40), 0.005)
        assertEquals(110.0, freqOf(45), 1e-9)
        assertEquals(329.63, freqOf(64), 0.005)
        assertEquals(261.63, freqOf(60), 0.005) // middle C
        assertEquals("E2", noteName(40)); assertEquals("C4", noteName(60)); assertEquals("A#3", noteName(58)); assertEquals("E1", noteName(28))
        // One semitone is 100 cents; 442.55 Hz is 10 cents above 440 (440 × 2^(10/1200)).
        assertEquals(100.0, cents(freqOf(70), freqOf(69)), 1e-9)
        assertEquals(10.0, cents(440 * Math.pow(2.0, 10 / 1200.0), 440.0), 1e-9)
        // A4 = 432: A2 = 108 Hz exactly, E2 = 80.91 Hz.
        assertEquals(108.0, freqOf(45, 432.0), 1e-9)
        assertEquals(80.91, freqOf(40, 432.0), 0.005)
    }

    @Test fun detectsSyntheticStrings() {
        // Pure sines of the open strings: within 0.2 Hz.
        assertEquals(110.0, listen(tone(110.0, 12000.0), 44100)!!, 0.2)
        assertEquals(329.63, listen(tone(329.63, 12000.0), 44100)!!, 0.3)
        assertEquals(41.20, listen(tone(41.20, 12000.0), 44100)!!, 0.1) // bass low E
        // A plucked low E is mostly harmonics: the 2nd and 3rd louder than the fundamental must still read 82.41, not 164.8.
        assertEquals(82.41, listen(tone(82.41, 5000.0, 9000.0, 6000.0), 44100)!!, 0.2)
        // A slightly flat D string (146 Hz) is found within 0.2 Hz, so the tuner shows about −10 cents.
        assertEquals(146.0, listen(tone(146.0, 8000.0, 4000.0), 44100)!!, 0.2)
    }

    @Test fun silenceAndNoiseGiveNoPitch() {
        assertNull(listen(ShortArray(4096), 44100))
        assertNull(listen(tone(110.0, 50.0), 44100)) // about −56 dBFS: too quiet to trust
        val rnd = Random(7)
        assertNull(listen(ShortArray(4096) { (rnd.nextGaussian() * 6000).toInt().toShort() }, 44100))
        assertNull(listen(ShortArray(0), 44100))
        assertNull(detectPitch(DoubleArray(500), 44100)) // too short for the lowest note
        // Smoothing glides within a note but jumps to a new one.
        assertEquals(220.0, smoothPitch(110.0, 220.0, 0.5), 1e-9)
        assertEquals(110.0 * Math.pow(2.0, 5 / 1200.0), smoothPitch(110.0, 110.0 * Math.pow(2.0, 10 / 1200.0), 0.5), 1e-9)
    }

    @Test fun checkFrequencyByHand() {
        // 146 Hz against D3 = 146.83 Hz: 1200 × log2(146 / 146.832) = −9.8 cents, so tighten.
        val o = run()
        assertEquals("D3 (146.83 Hz)", o.items[0].second)
        assertEquals("−9.8 cents (flat)", o.items[1].second)
        assertEquals("String 4, D3 (146.83 Hz), −9.8 cents (flat)", o.items[2].second)
        assertEquals("Tighten a little to raise the pitch", o.items[3].second)
        assertEquals("Loosen to lower the pitch", advice(35.0)); assertEquals("In tune", advice(-5.0))
        assertEquals(listOf("6", "E2", "82.41 Hz"), o.rows[0])
        assertEquals(listOf("1", "E4", "329.63 Hz"), o.rows[5])
        // Capo at 2: the low string sounds F#2 = 92.50 Hz; 165 Hz is near E3 (164.81 Hz, +2.0 cents) = in tune.
        val c = run(mapOf("capo" to "2", "freq" to "165"))
        assertEquals(listOf("6", "F#2", "92.50 Hz"), c.rows[0])
        assertEquals("In tune", c.items[3].second)
        // Ukulele: string 4 is the high G4 (392.00 Hz), string 1 is A4.
        val u = run(mapOf("tuning" to Tuning.UKULELE.label, "freq" to "440"))
        assertEquals(listOf("4", "G4", "392.00 Hz"), u.rows[0])
        assertEquals("String 1, A4 (440.00 Hz), 0.0 cents (exact)", u.items[2].second)
        // 300 Hz in standard tuning is 1.6 semitones below E4: not an open string.
        assertTrue(run(mapOf("freq" to "300")).items[3].second.startsWith("Not near an open string: 2 semitones below string 1"))
    }

    @Test fun badInputIsRefused() {
        val e = assertThrows(InputError::class.java) { run(mapOf("a4" to "500")) }
        assertTrue(e.message!!.contains("at most 480"))
        assertThrows(InputError::class.java) { run(mapOf("capo" to "1.5")) }
        assertThrows(InputError::class.java) { run(mapOf("capo" to "13")) }
        assertThrows(InputError::class.java) { run(mapOf("freq" to "")) }
        assertThrows(InputError::class.java) { run(mapOf("freq" to "0")) }
        assertThrows(InputError::class.java) { run(mapOf("freq" to "1,46")) }
        assertThrows(InputError::class.java) { run(mapOf("tuning" to "Banjo")) }
    }
}
