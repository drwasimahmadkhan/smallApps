package com.smallapps.tripplanner

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("today" to "2026-12-16") + m) }

    @Test fun defaults() {
        // Day 1: 4,000 + 36,000 = 40,000; day 2: 8,000 + 3,500 = 11,500; day 3: 6,000; day 4: fuel 20,000. Total 77,500 / 4 = 19,375.
        // 22 Dec 2026 is a Tuesday; 4 days end on Friday 25 Dec. From 16 Dec the trip is 6 days away.
        val o = run()
        assertEquals("Tue 22 Dec to Fri 25 Dec 2026 (4 days, 3 nights)", o.items[0].second)
        assertEquals("Starts in 6 days", o.items[1].second)
        assertEquals("Rs 77,500", o.items[2].second)
        assertEquals("Rs 19,375", o.items[3].second)
        assertEquals("Day 1 (Tue 22 Dec): Rs 40,000", o.items[4].second)
        assertEquals("None", o.items[5].second); assertEquals("None", o.items[6].second)
        assertEquals(listOf("4", "Fri 25 Dec", "Any time", "Fuel for the round trip", "20,000"), o.rows.last())
        assertTrue(o.text!!.startsWith("Day 1, Tuesday 22 December\n  06:00 Leave Islamabad by car\n  13:00 Lunch at Balakot (Rs 4,000)"))
    }

    @Test fun duringAndAfter() {
        assertEquals("Day 2 today: 09:00 Jeep to Lake Saif-ul-Malook; 14:00 Lunch at the lake", run(mapOf("today" to "2026-12-23")).items[1].second)
        assertEquals("Ended 2 days ago", run(mapOf("today" to "2026-12-27")).items[1].second)
    }

    @Test fun gapsAndClashes() {
        // A 3-day trip with nothing on day 2 and two things at 10:00 on day 1; sorted by time, untimed last.
        val o = run(mapOf("days" to "3", "people" to "3", "plan" to "1, , Snacks, 900\n1, 10:00, Museum, 600\nday 1, 10:00, Zoo, 300\n3, 9:15, Train home, 4500"))
        assertEquals("Day 2 (Wed 23 Dec)", o.items[5].second)
        assertEquals("Day 1 10:00: Museum and Zoo", o.items[6].second)
        assertEquals("Rs 2,100", o.items[3].second)
        assertEquals(listOf("Museum", "Zoo", "Snacks", "Train home"), o.rows.map { it[3] })
        assertTrue(o.text!!.contains("Day 2, Wednesday 23 December\n  Free day"))
        // A trip over New Year shows both years; a plan with no costs says so.
        val ny = run(mapOf("start" to "2026-12-30", "days" to "4", "plan" to "1, 10:00, Fireworks\n4, , Fly home"))
        assertEquals("Wed 30 Dec 2026 to Sat 2 Jan 2027 (4 days, 3 nights)", ny.items[0].second); assertEquals("No costs entered", ny.items[4].second)
        assertEquals("Day 2 (Thu 31 Dec), Day 3 (Fri 1 Jan)", ny.items[5].second)
        assertEquals("1 day, 0 nights", run(mapOf("days" to "1", "plan" to "1, 10:00, Picnic")).items[0].second.substringAfter("(").removeSuffix(")"))
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { parsePlan("", 4) }
        assertThrows(InputError::class.java) { parsePlan("5, 10:00, Extra day, 0", 4) }
        assertThrows(InputError::class.java) { parsePlan("1, 25:00, Late, 0", 4) }
        assertThrows(InputError::class.java) { parsePlan("1, 10:00, Hotel, lots", 4) }
        assertThrows(InputError::class.java) { parsePlan("1, 10:00", 4) }
        assertThrows(InputError::class.java) { run(mapOf("days" to "0")) }
        assertThrows(InputError::class.java) { run(mapOf("people" to "2.5")) }
    }

    @Test fun groupedCostIsRead() {
        val s = parsePlan("2, 09:00, Jeep to the lake, 8,000\n3, , Hotel, Rs 1,25,000", 3)
        assertEquals(8000.0, s[0].cost, 0.0); assertEquals(125000.0, s[1].cost, 0.0)
    }
}
