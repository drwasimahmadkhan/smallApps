package com.smallapps.bmiandbodytracker

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + m) }

    @Test fun defaults() {
        // 5'7 = 67 in = 170.18 cm, so height squared is 2.8961 m2. 79.4 / 2.8961 = 27.4 (Asian obese from 25).
        // 84 -> 79.4 is -4.6 kg over 105 days (15 weeks) = -0.31 kg a week; BMI 29.0 -> 27.4 = -1.6.
        // Healthy 18.5 x 2.8961 = 53.6 to 22.9 x 2.8961 = 66.3 kg, so 13.1 kg to lose.
        // Goal 72: BMI 24.9; 7.4 kg at 4.6/105 kg a day = 168.9 -> 169 days after Tue 15 Dec = Wed 2 June 2027.
        val o = run()
        assertEquals("27.4, Obese (Asian scale)", o.items[0].second)
        assertEquals("-4.6 kg since 2026-09-01 (BMI -1.6)", o.items[1].second)
        assertEquals("-0.31 kg a week", o.items[2].second)
        assertEquals("53.6 to 66.3 kg", o.items[3].second)
        assertEquals("Lose 13.1 kg", o.items[4].second)
        assertEquals("72 kg (BMI 24.9), about Wednesday, 2 June 2027 at this pace", o.items[5].second)
        assertEquals("170.2 cm (5 ft 7 in)", o.items[6].second)
        assertEquals(listOf("2026-09-29", "82.6 kg", "28.5", "-1.4", "Obese"), o.rows[1])
    }

    @Test fun internationalScale() {
        // Healthy top 24.9 x 2.8961 = 72.1 kg; 79.4 - 72.1 = 7.3 kg. BMI 27.4 is overweight on this scale.
        val o = run(mapOf("scale" to "International (WHO)"))
        assertEquals("27.4, Overweight (international scale)", o.items[0].second)
        assertEquals("53.6 to 72.1 kg", o.items[3].second); assertEquals("Lose 7.3 kg", o.items[4].second)
        assertEquals("Overweight", category(22.96, true)); assertEquals("Healthy", category(22.94, true))
    }

    @Test fun heightsAndOneEntry() {
        assertEquals(170.18, parseHeight("5 ft 7 in"), 1e-9); assertEquals(182.88, parseHeight("6'"), 1e-9); assertEquals(165.0, parseHeight("165 cm"), 1e-9)
        // 1.65 m: 60 / 2.7225 = 22.0, healthy, so nothing to lose; one weight cannot show a trend.
        val o = run(mapOf("height" to "165", "log" to "2026-12-01, 60", "goal" to ""))
        assertEquals("22.0, Healthy (Asian scale)", o.items[0].second)
        assertEquals("Needs weights on two different dates", o.items[2].second)
        assertEquals("You are in it", o.items[4].second)
        assertEquals(6, o.items.size)
    }

    @Test fun unsafeGoal() {
        // 50 / 2.8961 = 17.3, below 18.5, so no date is promised.
        // 0.1 kg in 334 days: 19.9 kg more would take about 66,000 days.
        assertEquals("60 kg (BMI 20.7); more than 3 years away at the current trend", run(mapOf("goal" to "60", "log" to "2026-01-01, 80\n2026-12-01, 79.9")).items[5].second)
        assertEquals("50 kg (BMI 17.3) is below a healthy BMI; please choose a goal of at least 53.6 kg", run(mapOf("goal" to "50")).items[5].second)
    }

    @Test fun boundaryAndPassedGoal() {
        // 170 cm: 2.89 m2. 66.3 kg is BMI 22.94, shown as 22.9 and Healthy on the Asian scale, so nothing to lose,
        // even though 66.3 is a little over 22.9 x 2.89 = 66.2 kg.
        val o = run(mapOf("height" to "170", "log" to "2026-12-01, 66.3", "goal" to ""))
        assertEquals("22.9, Healthy (Asian scale)", o.items[0].second); assertEquals("You are in it", o.items[4].second)
        // From 84 down to 79.4 the goal of 80 has been passed: 80 / 2.8961 = BMI 27.6.
        assertEquals("80 kg (BMI 27.6) reached (now 79.4 kg)", run(mapOf("goal" to "80")).items[5].second)
        // A weight written with a grouping comma is one number (refused as too heavy), not split into two fields.
        val e = assertThrows(InputError::class.java) { parseLog("2026-09-01, 1,200") }
        assertEquals("Weight on line 1 must be at most 350.", e.message)
        assertTrue(run().note.contains("Western Pacific Region"))
    }

    @Test fun badInput() {
        assertThrows(InputError::class.java) { parseHeight("5.7") }
        assertEquals("Write the height in cm: 1.7 m is 170 cm.", assertThrows(InputError::class.java) { parseHeight("1.7") }.message)
        assertThrows(InputError::class.java) { parseHeight("5'13") }
        assertThrows(InputError::class.java) { parseHeight("300") }
        assertThrows(InputError::class.java) { parseLog("2026-09-01") }
        assertThrows(InputError::class.java) { parseLog("2026-09-01, 500") }
        val e = assertThrows(InputError::class.java) { parseLog("") }
        assertEquals("Add at least one weight, like \"2026-12-15, 79.4\".", e.message)
    }
}
