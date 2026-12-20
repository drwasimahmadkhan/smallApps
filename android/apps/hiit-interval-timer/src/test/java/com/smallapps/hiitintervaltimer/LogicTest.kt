package com.smallapps.hiitintervaltimer

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + m) }

    @Test fun defaults() {
        // 3:00 warm-up + 2 sets x 8 rounds x (40 + 20 s) = 16:00 + 1:00 between sets + 2:00 cool-down = 22:00.
        // Work 16 x 40 s = 10:40 = 48% of 22:00; rest 16 x 20 s + 1:00 = 6:20. 35 parts, so 34 changes.
        val o = run()
        assertEquals("22:00", o.items[0].second)
        assertEquals("10:40 (48% of the session)", o.items[1].second)
        assertEquals("6:20 (including 1:00 between sets)", o.items[2].second)
        assertEquals("5:00", o.items[3].second)
        assertEquals("2 : 1", o.items[4].second)
        assertEquals("34 (16 work intervals)", o.items[5].second)
        assertEquals("Each set: Jumping jacks, Squats, Push-ups, Mountain climbers, Jumping jacks, Squats, Push-ups, Mountain climbers", o.text)
        assertEquals(listOf("3:00", "0:40", "Set 1, round 1 work: Jumping jacks"), o.rows[1])
        assertEquals(listOf("3:40", "0:20", "Rest"), o.rows[2])
        assertEquals(listOf("10:00", "0:40", "Set 1, round 8 work: Mountain climbers"), o.rows[15])
        assertEquals(listOf("11:00", "1:00", "Rest between sets"), o.rows[17])
        assertEquals(listOf("12:00", "0:40", "Set 2, round 1 work: Jumping jacks"), o.rows[18])
        assertEquals(listOf("20:00", "2:00", "Cool-down"), o.rows[34])
    }

    @Test fun tabata() {
        // 8 x (20 + 10) = 240 s = 4:00; work 160 s = 2:40 = 67%.
        val o = run(mapOf("work" to "20", "rest" to "10s", "rounds" to "8", "sets" to "1", "warm" to "0", "cool" to "0", "exercises" to ""))
        assertEquals("4:00", o.items[0].second); assertEquals("2:40 (67% of the session)", o.items[1].second)
        assertEquals("1:20", o.items[2].second); assertEquals("2 : 1", o.items[4].second); assertEquals("15 (8 work intervals)", o.items[5].second)
        assertNull(o.text); assertEquals(listOf("0:00", "0:20", "round 1 work"), o.rows[0]); assertEquals(16, o.rows.size)
    }

    @Test fun oddSettings() {
        val o = run(mapOf("rest" to "0", "rounds" to "2", "sets" to "1", "exercises" to "Burpees\nLunges\nPlank"))
        assertEquals("No rest", o.items[4].second)
        assertEquals("Each set: Burpees, Lunges\n(Only the first 2 exercises fit in a set.)", o.text)
        assertEquals(90, parseSecs("1:30", "x", 0, 600)); assertEquals(45, parseSecs("45 sec", "x", 0, 600))
        assertEquals("1:05:00", mss(3900))
        assertEquals("3 : 2", run(mapOf("work" to "45", "rest" to "30")).items[4].second)
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { run(mapOf("work" to "0")) }
        assertThrows(InputError::class.java) { run(mapOf("work" to "fast")) }
        assertThrows(InputError::class.java) { run(mapOf("work" to "1:75")) }
        assertThrows(InputError::class.java) { run(mapOf("rest" to "-10")) }
        assertThrows(InputError::class.java) { run(mapOf("rounds" to "2.5")) }
        assertThrows(InputError::class.java) { run(mapOf("sets" to "0")) }
        val e = assertThrows(InputError::class.java) { run(mapOf("rounds" to "50", "sets" to "20", "work" to "5:00")) }
        assertEquals("That session is 89:17:20 long. Keep it under 4 hours: fewer rounds or sets.", e.message)
    }
}
