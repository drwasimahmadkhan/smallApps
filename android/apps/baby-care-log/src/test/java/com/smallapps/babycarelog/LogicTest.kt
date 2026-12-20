package com.smallapps.babycarelog

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("now" to "21:30") + m) }

    @Test fun dayTotals() {
        // Bottles 90 + 100 + 110 = 300 ml; breastfeeds 20 + 15 + 20 + 15 = 70 min; 7 feeds.
        // Sleep 150 + 75 + 45 + 120 = 390 min = 6 h 30 min, longest 2 h 30 min. Wet 3 + 1 (both) = 4, dirty 1 + 1 = 2, 5 changes.
        val o = run()
        assertEquals("Feeds" to "7 (3 bottles, 300 ml; 4 breastfeeds, 70 min)", o.items[1])
        assertEquals("6 h 30 min in 4 sleeps; longest 2 h 30 min", o.items[3].second)
        assertEquals("4 wet, 2 dirty (5 changes)", o.items[4].second)
        assertEquals("Right (last was left)", o.items[2].second)
        // 4.5 kg x 150 ml = 675 ml.
        assertEquals("About 675 ml a day if fully bottle-fed (150 ml per kg, under 6 months)", o.items[6].second)
    }

    @Test fun nextFeed() {
        // Last feed 20:30; at 21:30 that is 1 h ago and 3 hours on is 23:30. At 23:45 it is overdue.
        assertEquals("20:30 (1 h ago); next around 23:30", run().items[0].second)
        assertEquals("20:30 (3 h 15 min ago); next feed is due now", run(mapOf("now" to "23:45")).items[0].second)
        // Across midnight: fed 23:00, now 00:40 -> 1 h 40 min ago; next at 02:00.
        assertEquals("23:00 (1 h 40 min ago); next around 02:00", run(mapOf("log" to "23:00 bottle 120", "now" to "00:40")).items[0].second)
    }

    @Test fun parsing() {
        assertEquals(90, parseDuration("1h30", "x")); assertEquals(90, parseDuration("1.5h", "x")); assertEquals(45, parseDuration("45min", "x"))
        assertEquals(Entry(510, Kind.BREAST, 12, 'L'), parseDay("08:30 breast left 12")[0])
        assertEquals(Entry(510, Kind.BREAST, 25, 'B'), parseDay("08:30 breast L 10 R 15")[0])
        assertEquals(listOf("08:30", "Breastfeed (left)", "12 min"), run(mapOf("log" to "08:30 breast left 12")).rows[0])
        val o = run(mapOf("log" to "07:00 wet", "weight" to ""))
        assertEquals("No feeds logged yet", o.items[0].second); assertEquals("None logged", o.items[3].second); assertEquals(6, o.items.size)
    }

    @Test fun sidesAndWetCheck() {
        // Last breastfeed used both sides, so no side is suggested over an older one-side feed.
        val o = run(mapOf("log" to "06:00 breast 10 L\n09:00 breast L 10 R 10"))
        assertEquals("Either (last feed used both sides)", o.items[2].second)
        assertEquals(listOf("09:00", "Breastfeed (both sides)", "20 min"), o.rows[1])
        // 6 wet (4 wet + 2 both) is the usual sign of enough milk; 3 dirty (1 dirty + 2 both), 7 changes.
        val w = run(mapOf("log" to "01:00 wet\n04:00 wet\n07:00 both\n10:00 wet\n13:00 dirty\n16:00 both\n19:00 pee"))
        assertEquals("6 wet, 3 dirty (7 changes)", w.items[4].second)
        assertEquals("6 wet: a good sign of enough milk", w.items[5].second)
    }

    @Test fun badInput() {
        assertThrows(InputError::class.java) { parseDay("8 bottle 90") }
        assertThrows(InputError::class.java) { parseDay("08:30 bottle") }
        assertThrows(InputError::class.java) { parseDay("08:30 bottle 900") }
        assertThrows(InputError::class.java) { parseDay("08:30 sleep 20h") }
        val e = assertThrows(InputError::class.java) { parseDay("08:30 cried") }
        assertEquals("Line 1: after the time write bottle, breast, sleep, wet, dirty or both, like \"08:30 bottle 90\".", e.message)
        assertThrows(InputError::class.java) { run(mapOf("every" to "0")) }
    }
}
