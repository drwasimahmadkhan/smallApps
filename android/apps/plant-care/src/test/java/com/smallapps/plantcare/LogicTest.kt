package com.smallapps.plantcare

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test
import java.time.LocalDate

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("today" to "2026-12-16") + m) }

    @Test fun today() {
        // Aloe 25 Nov + 14 = 9 Dec (7 days late), rose 12 Dec + 3 = 15 Dec (1 day late): both today.
        // Money plant 13 + 4 = 17 Dec and tulsi 15 + 2 = 17 Dec: tomorrow. Snake plant 10 + 12 = 22 Dec.
        val o = run()
        assertEquals("Aloe vera, Rose", o.items[0].second)
        assertEquals("Aloe vera (7 days), Rose (1 day)", o.items[1].second)
        assertEquals("Money plant, Tulsi", o.items[2].second)
        assertEquals(listOf("Snake plant", "12 days", "2026-12-10", "2026-12-22", "in 6 days"), o.rows[4])
    }

    @Test fun schedule() {
        // Rose from today every 3: 16, 19, 22. Tulsi 17, 19, 21. Money plant 17, 21. Aloe 16. Snake 22. Total 3+3+2+1+1 = 10.
        val o = run()
        assertEquals("10", o.items[3].second)
        assertEquals(listOf("Wed 16 Dec: Aloe vera, Rose", "Thu 17 Dec: Money plant, Tulsi", "Fri 18 Dec: -", "Sat 19 Dec: Tulsi, Rose",
            "Sun 20 Dec: -", "Mon 21 Dec: Money plant, Tulsi", "Tue 22 Dec: Rose, Snake plant"), o.text!!.lines())
    }

    @Test fun weather() {
        // A third sooner: 4 -> 3, 2 -> 1, 14 -> 9, 3 -> 2, 12 -> 8. A third later: 4 -> 5, 14 -> 19.
        assertEquals(listOf(3, 1, 9, 2, 8), listOf(4, 2, 14, 3, 12).map { adjusted(it, "Hot and dry") })
        assertEquals(listOf(5, 19), listOf(4, 14).map { adjusted(it, "Cool or rainy") })
        val o = run(mapOf("weather" to "Hot and dry (water a third sooner)"))
        assertEquals("Money plant, Tulsi, Aloe vera, Rose", o.items[0].second)
        assertEquals("Aloe vera (12 days), Rose (2 days)", o.items[1].second)
        assertEquals("3 days (normally 4)", o.rows.first { it[0] == "Money plant" }[1])
    }

    @Test fun nothingDue() {
        val o = run(mapOf("plants" to "Cactus, 20, 2026-12-10"))
        assertEquals("Nothing; all plants are fine", o.items[0].second); assertEquals("None", o.items[1].second); assertEquals("0", o.items[3].second)
    }

    @Test fun badInput() {
        val today = LocalDate.of(2026, 12, 16)
        assertThrows(InputError::class.java) { parsePlants("Tulsi, 2", today) }
        assertThrows(InputError::class.java) { parsePlants("Tulsi, 0, 2026-12-15", today) }
        assertThrows(InputError::class.java) { parsePlants("Tulsi, 2, 2026-12-20", today) }
        val e = assertThrows(InputError::class.java) { parsePlants("  ", today) }
        assertEquals("Add at least one plant.", e.message)
    }
}
