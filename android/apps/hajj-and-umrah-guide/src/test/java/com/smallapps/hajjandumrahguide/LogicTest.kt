package com.smallapps.hajjandumrahguide

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    private fun run(m: Map<String, String> = emptyMap()) = spec.compute(spec.defaults() + m)

    @Test fun umrahChecklist() {
        // Umrah: ihram, intention, enter, Tawaf, two rak'ahs, Sa'i, hair = 7 steps; ihram and Tawaf are essential.
        val o = run(mapOf("done" to "1-4, 6"))
        assertEquals(7, o.rows.size)
        assertEquals("5 of 7 steps done", o.items[0].second)
        assertEquals("5. Two rak'ahs and Zamzam", o.items[1].second)
        assertEquals("2, 4", o.items[2].second)
        assertEquals(listOf("✓", "✓", "✓", "✓", "", "✓", ""), o.rows.map { it[4] })
        assertTrue(o.rows[5][3].startsWith("Start at Safa and end at Marwah"))
        assertTrue(o.items[3].second.startsWith("Labbayk Allahumma labbayk"))
        assertEquals("All steps done. May Allah accept it.", run(mapOf("done" to "1-7")).items[1].second)
    }

    @Test fun hajjTamattuWithDates() {
        // 7 Umrah steps + 10 Hajj steps when leaving on the 12th. Essential: Umrah ihram (2), Umrah Tawaf (4), Hajj ihram (8), Arafah (9), Ifadah (14).
        // Pebbles by hand: 7 on the 10th + 3 pillars x 7 on the 11th and 12th = 7 + 21 + 21 = 49.
        // 2027-05-14 is a Friday (149 days after Wednesday 2026-12-16; 149 = 21 weeks + 2 days), so Arafah is Saturday 15 May.
        val o = run(mapOf("mode" to "Hajj Tamattu' (Umrah, then Hajj)", "day8" to "2027-05-14"))
        assertEquals(17, o.rows.size)
        assertEquals("2, 4, 8, 9, 14", o.items[2].second)
        assertEquals("49: 7 on the 10th, then 21 a day on the 11th and 12th", o.items[3].second)
        assertEquals("8 Dhul Hijjah is Friday, 14 May 2027; the Day of Arafah is Saturday, 15 May 2027", o.items[4].second)
        assertEquals("9 Dhul Hijjah, Saturday, 15 May 2027", o.rows[8][1])
        assertEquals("9 Dhul Hijjah, Saturday, 15 May 2027, after sunset", o.rows[9][1])
        assertEquals("Before 8 Dhul Hijjah", o.rows[0][1])
        assertEquals("Before leaving Makkah", o.rows[16][1])
        // Staying for the 13th adds one step and 21 pebbles: 70.
        val s = run(mapOf("mode" to "Hajj Tamattu' (Umrah, then Hajj)", "stay13" to "true"))
        assertEquals(18, s.rows.size)
        assertEquals(70, pebbles(true)); assertEquals(49, pebbles(false))
        assertEquals("13 Dhul Hijjah", s.rows[16][1])
        assertEquals("Enter the date of 8 Dhul Hijjah to see them", s.items[4].second)
    }

    @Test fun packingList() {
        val p = run(mapOf("mode" to "Packing list", "done" to "1 2 3 10"))
        assertEquals(18, p.rows.size)
        assertEquals("4 of 18 items packed", p.items[0].second)
        assertEquals("4. Return ticket and hotel details", p.items[1].second)
        assertEquals(listOf("3", "Vaccination certificate (Saudi Arabia requires meningitis ACWY; check current rules)", "✓"), p.rows[2])
        assertEquals(setOf(1, 3, 5, 6, 7, 8), parseDone("1, 3 5-8", 10))
        assertEquals(emptySet<Int>(), parseDone("  ", 10))
    }

    @Test fun badInput() {
        val e = assertThrows(InputError::class.java) { run(mapOf("done" to "1, 9")) } // Umrah has 7 steps
        assertTrue(e.message!!.contains("from 1 to 7"))
        assertThrows(InputError::class.java) { run(mapOf("done" to "one")) }
        assertThrows(InputError::class.java) { run(mapOf("done" to "5-3")) }
        assertThrows(InputError::class.java) { run(mapOf("done" to "0")) }
        assertThrows(InputError::class.java) { run(mapOf("mode" to "Hajj Tamattu' (Umrah, then Hajj)", "day8" to "14-05-2027")) }
        assertThrows(InputError::class.java) { run(mapOf("mode" to "Hajj Tamattu' (Umrah, then Hajj)", "day8" to "2027-02-30")) }
    }
}
