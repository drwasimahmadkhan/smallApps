package com.smallapps.tasbeehcounter

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test
import java.time.LocalDate

class LogicTest {
    private val today = LocalDate.parse("2026-12-16")
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("today" to "2026-12-16") + m) }

    @Test fun defaults() {
        // 45 counted: 33 SubhanAllah done, then 12 of 33 Alhamdulillah. 45 of 100. On 33 beads: 1 round + 12; 100 = 3 rounds + 1.
        // Today: Istighfar 100 (met), Durood 33 (67 left), Kalima 0. 15 Dec: 100, 70 + 30, 100 all met; 14 Dec all met -> 2 days.
        // Last 7 days: 300 + 300 + 133 = 733.
        val o = run()
        assertEquals("Alhamdulillah, 12 of 33 (21 to go)", o.items[0].second)
        assertEquals("45 of 100 (45%)", o.items[1].second)
        assertEquals("On your 33-bead tasbih" to "1 full round + 12 beads", o.items[2])
        assertEquals("100 = 3 full rounds + 1 bead", o.items[3].second)
        assertEquals("1 of 3", o.items[4].second)
        assertEquals("2 days (finish today to keep it going)", o.items[5].second)
        assertEquals("733 in total", o.items[6].second)
        assertEquals("SubhanAllah: 33 ✓\nAlhamdulillah: 12 of 33\nAllahu Akbar: 0 of 34", o.text)
        assertEquals(listOf("Istighfar", "100", "100", "Done", "3 days"), o.rows[0])
        assertEquals(listOf("Durood Shareef", "33", "100", "67", "2 days"), o.rows[1])
        assertEquals(listOf("Kalima Tayyiba", "0", "100", "100", "2 days"), o.rows[2])
    }

    @Test fun sittingEdges() {
        assertEquals("Alhamdulillah, 0 of 33 (33 to go)", run(mapOf("count" to "33")).items[0].second)
        assertEquals("Sitting complete", run(mapOf("count" to "100")).items[0].second)
        val o = run(mapOf("count" to "107")); assertEquals("Sitting complete (+7 extra)", o.items[0].second); assertEquals("100 of 100 (100%)", o.items[1].second)
        assertEquals("SubhanAllah, 0 of 33 (33 to go)", run(mapOf("count" to "0")).items[0].second)
        val h = run(mapOf("beads" to "100")); assertEquals("45 beads (no full round yet)", h.items[2].second); assertEquals("100 = 1 full round", h.items[3].second)
        assertEquals("2 full rounds", beads(198, 99))
    }

    @Test fun allMetToday() {
        val log = buildSpec().defaults()["log"] + "\n2026-12-16, Durood Shareef, 67\n2026-12-16, kalima tayyiba, 100"
        val o = run(mapOf("log" to log))
        assertEquals("3 of 3", o.items[4].second); assertEquals("3 days", o.items[5].second); assertEquals("Done", o.rows[2][3])
        assertEquals("0 days", run(mapOf("log" to "")).items[5].second)
    }

    @Test fun bigLogDoesNotOverflow() {
        // 3,000 lines of 1,000,000 today = 3,000,000,000, more than an Int holds (2,147,483,647). It must not wrap to a negative number.
        val o = run(mapOf("log" to List(3000) { "2026-12-16, Istighfar, 1000000" }.joinToString("\n")))
        assertEquals("3,000,000,000 in total", o.items[6].second)
        assertEquals(listOf("Istighfar", "3,000,000,000", "100", "Done", "1 day"), o.rows[0])
        assertEquals("1 of 3", o.items[4].second)
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { parseTargets("SubhanAllah", "sitting") }
        assertThrows(InputError::class.java) { parseTargets("SubhanAllah, 0", "sitting") }
        assertThrows(InputError::class.java) { parseTargets("", "sitting") }
        assertThrows(InputError::class.java) { parseLog("2026-12-17, Istighfar, 100", today) }
        assertThrows(InputError::class.java) { parseLog("2026-12-15, Istighfar, many", today) }
        assertThrows(InputError::class.java) { run(mapOf("count" to "-1")) }
        assertThrows(InputError::class.java) { run(mapOf("count" to "4.5")) }
        assertThrows(InputError::class.java) { run(mapOf("daily" to "Istighfar, 100\nistighfar, 50")) }
    }

    @Test fun groupedCountsAreRead() {
        assertEquals(1000, parseTargets("Durood, 1,000", "daily")[0].count)
        assertEquals(1500, parseLog("2026-12-15, Istighfar, 1,500", today)[0].count)
    }
}
