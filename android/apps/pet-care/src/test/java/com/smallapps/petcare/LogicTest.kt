package com.smallapps.petcare

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test
import java.time.LocalDate

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("today" to "2026-12-16") + m) }

    @Test fun feedingAndBag() {
        // 70 g in 2 meals = 35 g each; a 1.2 kg bag lasts 1200 / 70 = 17.1 days, so from 1 Dec it runs out on 18 Dec (2 days left).
        // Per 30 days: 70 x 30 = 2,100 g = 1.75 bags x Rs 2,400 = Rs 4,200.
        val o = run()
        assertEquals("Billu's feeding times" to "08:00, 20:00 (35 g each)", o.items[0])
        assertEquals("Lasts about 17 days; buy a new one by Friday, 18 December 2026 (2 days left)", o.items[1].second)
        assertEquals("Rs 4,200", o.items[2].second)
        // Three meals from 07:00 to 21:30 are 7 h 15 min apart.
        assertEquals("07:00, 14:15, 21:30 (23.3 g each)", run(mapOf("meals" to "3", "first" to "7:00", "last" to "21:30")).items[0].second)
    }

    @Test fun careDue() {
        // Deworming 10 Sep + 3 months = 10 Dec (6 days late); check-up 15 Jun + 6 months = 15 Dec (1 day late);
        // nail trim 5 Dec + 2 weeks = 19 Dec; flea 20 Nov + 1 month = 20 Dec; rabies 20 Jan 2026 + 1 year = 20 Jan 2027 (15 + 20 = 35 days).
        val o = run()
        assertEquals("Deworming (6 days), Vet check-up (1 day)", o.items[3].second)
        assertEquals("Nail trim (in 3 days), Flea and tick treatment (in 4 days)", o.items[4].second)
        assertEquals("Nail trim, Saturday, 19 December 2026", o.items[5].second)
        assertEquals(listOf("Deworming", "2026-09-10", "3 months", "2026-12-10", "6 days late"), o.rows[0])
        assertEquals(listOf("Rabies vaccine", "2026-01-20", "1 year", "2027-01-20", "in 35 days"), o.rows[4])
    }

    @Test fun intervalsAndEmpty() {
        assertEquals(LocalDate.of(2027, 2, 28), parseEvery("every 1 month", "x").after(LocalDate.of(2027, 1, 31)))
        assertEquals(Every(90, "day"), parseEvery("90", "x"))
        val o = run(mapOf("care" to "", "opened" to "2026-11-01"))
        assertEquals("Nothing", o.items[3].second); assertEquals("Nothing ahead", o.items[5].second)
        assertEquals("Lasts about 17 days; should have run out on Wednesday, 18 November 2026", o.items[1].second)
    }

    @Test fun tinyBag() {
        // 0.05 kg = 50 g at 70 g a day lasts under a day; 0.1 kg = 100 g lasts 1 day (1.4), so it runs out 2 Dec.
        assertEquals("Lasts less than a day; should have run out on Tuesday, 1 December 2026", run(mapOf("bag" to "0.05")).items[1].second)
        assertEquals("Lasts about 1 day; should have run out on Wednesday, 2 December 2026", run(mapOf("bag" to "0.1")).items[1].second)
        // Less than 1 g a day used to be accepted and pushed the run-out date thousands of years ahead.
        assertThrows(InputError::class.java) { run(mapOf("food" to "0.0001")) }
    }

    @Test fun badInput() {
        assertThrows(InputError::class.java) { parseCare("Deworming, 2026-09-10") }
        assertThrows(InputError::class.java) { parseCare("Deworming, 2026-09-10, sometimes") }
        assertThrows(InputError::class.java) { parseEvery("0 days", "x") }
        assertThrows(InputError::class.java) { run(mapOf("food" to "0")) }
        assertThrows(InputError::class.java) { run(mapOf("care" to "Deworming, 2026-12-20, 3 months")) }
        assertThrows(InputError::class.java) { run(mapOf("first" to "25:00")) }
        val e = assertThrows(InputError::class.java) { run(mapOf("meals" to "2", "first" to "20:00", "last" to "08:00")) }
        assertEquals("The last meal must be later in the day than the first meal.", e.message)
    }
}
