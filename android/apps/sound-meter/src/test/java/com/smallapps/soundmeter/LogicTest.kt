package com.smallapps.soundmeter

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test
import kotlin.math.PI
import kotlin.math.sin

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + m) }
    private fun item(o: com.smallapps.common.Output, label: String) = o.items.first { it.first == label }.second

    /** One second of a [hz] sine with peak [amp], as the microphone would deliver it. */
    private fun sine(hz: Double, amp: Double, n: Int = 44100) =
        ShortArray(n) { i -> Math.round(amp * sin(2 * PI * hz * i / 44100)).toShort() }

    @Test fun microphoneLevelsFromSyntheticSines() {
        // A sine's RMS is peak / √2. Peak 16384 (half scale): 20·log10(0.5 / √2) = −6.021 − 3.010 = −9.03 dBFS.
        val half = sine(1000.0, 16384.0)
        assertEquals(16384 / Math.sqrt(2.0), rms(half), 0.5)
        assertEquals(-9.03, dbfs(rms(half)), 0.01)
        // A tenth of that peak is 20 dB lower.
        assertEquals(-29.03, dbfs(rms(sine(1000.0, 1638.4))), 0.02)
        // Silence and an empty block give the floor, not minus infinity.
        assertEquals(FLOOR_DBFS, dbfs(rms(ShortArray(4410))), 0.0)
        assertEquals(0.0, rms(ShortArray(0)), 0.0)
        // Android's reference sensitivity: RMS 2,500 = −22.35 dBFS should read 94 dB with the default offset.
        assertEquals(94.0, dbfs(2500.0) + DEFAULT_OFFSET, 0.06)
        // A full-scale square wave clips: every sample is at the end of the range.
        assertEquals(1.0, clippedShare(ShortArray(100) { if (it % 2 == 0) 32767 else -32768 }), 0.0)
        assertEquals(0.0, clippedShare(half), 0.0)
    }

    @Test fun levelsAverageAsEnergy() {
        // Two equal sounds of 80 dB make 83.01 dB (10·log10 2 = 3.01), not 160 or 80.
        assertEquals(83.01, fromEnergy(energy(80.0) * 2), 0.01)
        val st = LevelStats(0.1)
        listOf(60.0, 70.0, 80.0, 70.0).forEach { st.add(it) }
        assertEquals(60.0, st.min, 0.0); assertEquals(80.0, st.max, 0.0)
        // Energy mean: (1e6 + 1e7 + 1e8 + 1e7) / 4 = 3.025e7 -> 74.81 dB; four blocks of 0.1 s.
        assertEquals(74.81, st.leq, 0.01)
        assertEquals(0.4, st.seconds, 1e-9)
        // The slow display moves half way in energy: 60 and 70 dB -> (1e6 + 1e7) / 2 -> 67.40 dB.
        assertEquals(67.40, smoothDb(60.0, 70.0, 0.5), 0.01)
        assertEquals(70.0, smoothDb(null, 70.0, 0.5), 0.0)
    }

    @Test fun dailyDoseByHand() {
        // NIOSH: 85 dB for 480 min; 88 -> 240 min, 94 -> 60 min, 100 -> 15 min; below 80 dB not counted.
        assertEquals(240.0, allowedMinutes(88.0, Limit.NIOSH)!!, 1e-9)
        assertEquals(15.0, allowedMinutes(100.0, Limit.NIOSH)!!, 1e-9)
        assertEquals(120.0, allowedMinutes(100.0, Limit.OSHA)!!, 1e-9)
        assertEquals(null, allowedMinutes(79.9, Limit.NIOSH))
        // 120 min at 88 dB (half) + 30 min at 94 dB (half) + 300 min at 60 dB (nothing) = 100%, TWA 85.0 dB.
        val log = "Workshop, 88, 120\nRoad, 94, 30\nHome, 60, 300"
        val o = run(mapOf("log" to log))
        assertEquals("100%", item(o, "Daily noise dose"))
        assertEquals("85.0 dB", item(o, "8-hour average (TWA)"))
        assertEquals("At the daily limit: avoid more loud noise today", item(o, "Verdict"))
        assertEquals("Within the limit, but more than half used", item(run(mapOf("log" to "Workshop, 88, 150")), "Verdict"))
        assertEquals("None", item(o, "Time you can still spend at 85 dB today"))
        // Leq: 10·log10((120·10^8.8 + 30·10^9.4 + 300·10^6) / 450) = 85.27 dB over 7 h 30 min.
        assertEquals("85.3 dB over 7 h 30 min", item(o, "Average over the time logged (Leq)"))
        assertEquals(listOf("Workshop", "88", "2 h", "4 h", "50%"), o.rows[0])
        assertEquals(listOf("Home", "60", "5 h", "No limit (<80 dB)", "0%"), o.rows[2])
        // OSHA: 88 dB allowed 8 h × 2^(2/5) = 633.4 min, 94 dB 275.7 min -> 18.95% + 10.88% = 29.8%,
        // TWA 90 + 16.61·log10(0.2983) = 81.3 dB, time left at 85 dB (960 min allowed) = 0.7017 × 960 = 673.6 min.
        val osha = run(mapOf("log" to log, "limit" to Limit.OSHA.label))
        assertEquals("30%", item(osha, "Daily noise dose"))
        assertEquals("81.3 dB", item(osha, "8-hour average (TWA)"))
        assertEquals("11 h 14 min", item(osha, "Time you can still spend at 85 dB today"))
    }

    @Test fun defaultsAndCalibration() {
        // 78 dB is under the threshold; 30 min at 92 dB = 30 / (480 / 2^(7/3)) = 31.5%; 15 min at 100 dB = 100%.
        val o = run()
        assertEquals("131%", item(o, "Daily noise dose"))
        assertTrue(item(o, "Verdict").startsWith("Over the daily limit"))
        assertEquals("92.8 dB over 1 h 45 min", item(o, "Average over the time logged (Leq)"))
        // A real meter shows 72 while the app shows 68: the offset goes up by 4.
        val c = run(mapOf("real" to "72", "app" to "68"))
        assertEquals("120.4 dB", item(c, "Corrected calibration offset (type it above)"))
        assertTrue(run(mapOf("log" to "Fireworks, 145, 1")).items[1].second.startsWith("Danger"))
        assertEquals("under 1 s", duration(0.001)); assertEquals("53 s", duration(53.0 / 60))
    }

    @Test fun badInputIsRefused() {
        val e = assertThrows(InputError::class.java) { run(mapOf("log" to "Road, loud, 30")) }
        assertTrue(e.message!!.contains("dB on line 1"))
        assertThrows(InputError::class.java) { run(mapOf("log" to "Road, 80")) }
        assertThrows(InputError::class.java) { run(mapOf("log" to "Road, 200, 30")) }
        assertThrows(InputError::class.java) { run(mapOf("log" to "Road, 80, 0")) }
        assertThrows(InputError::class.java) { run(mapOf("log" to "A, 80, 1000\nB, 80, 500")) }
        assertThrows(InputError::class.java) { run(mapOf("log" to "  \n")) }
        assertThrows(InputError::class.java) { run(mapOf("real" to "70")) }
        assertThrows(InputError::class.java) { run(mapOf("real" to "120", "app" to "40")) }
        assertThrows(InputError::class.java) { run(mapOf("offset" to "1e9")) }
    }
}
