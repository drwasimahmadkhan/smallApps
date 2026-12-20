package com.smallapps.waterreminder

import com.smallapps.common.InputError
import com.smallapps.common.Reminders
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.LocalDate
import java.time.LocalDateTime

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + m) }

    @Test fun defaultGoalAndSchedule() {
        // 70 kg × 35 ml = 2,450 ml, + 30 min of exercise at 500 ml an hour = 250 ml, + 0 heat = 2,700 ml.
        // 2,700 / 250 = 10.8 glasses -> 11. Awake 07:00-23:00, every 60 min: 08:00 ... 22:00 = 15 reminders, 2,700 / 15 = 180 ml each.
        val o = run()
        assertEquals("2.7 L (2,700 ml)", o.items[0].second)
        assertEquals("11 glasses (10.8)", o.items[1].second)
        assertEquals("0 glasses, 0 ml, 0% of the goal", o.items[2].second)
        assertEquals("2,700 ml (about 11 glasses)", o.items[3].second)
        assertEquals("15 a day, 08:00 to 22:00, every 60 minutes", o.items[4].second)
        assertEquals("about 180 ml (0.7 glasses)", o.items[5].second)
        assertEquals("70 kg × 35 ml = 2,450 ml, + 250 ml exercise, + 0 ml heat", o.items[6].second)
        assertEquals(15, o.rows.size)
        assertEquals(listOf("08:00", "180", "0.7"), o.rows[0])
        assertEquals(listOf("15:00", "1,440", "5.8"), o.rows[7]) // 8 of 15 shares: 2,700 × 8 / 15 = 1,440 ml = 5.76 glasses
        assertEquals(listOf("22:00", "2,700", "10.8"), o.rows[14])
    }

    @Test fun progressAndRing() {
        // 60 kg × 30 ml = 1,800 + 500 heat = 2,300 ml; 4 glasses of 300 ml = 1,200 ml = 52.2%; 1,100 ml left = 3.7 glasses -> about 4.
        val m = mapOf("weight" to "60", "mlPerKg" to "30", "exercise" to "0", "hot" to "500", "glass" to "300", "drunk" to "4")
        val o = run(m)
        assertEquals("2.3 L (2,300 ml)", o.items[0].second)
        assertEquals("8 glasses (7.7)", o.items[1].second)
        assertEquals("4 glasses, 1,200 ml, 52% of the goal", o.items[2].second)
        assertEquals("1,100 ml (about 4 glasses)", o.items[3].second)
        assertEquals(1200.0 / 2300.0, ringFraction(1200.0, 2300.0), 1e-9)
        assertEquals(1.0, ringFraction(3000.0, 2300.0), 0.0)
        assertEquals(0.0, ringFraction(500.0, 0.0), 0.0)
        val done = run(m + ("drunk" to "8.5"))
        assertEquals("Nothing: goal reached", done.items[3].second)
        assertEquals("8.5 glasses, 2,550 ml, 111% of the goal", done.items[2].second)
    }

    @Test fun nightShiftAndPlan() {
        // Awake 14:00 to 06:00, every 120 minutes: 16:00, 18:00, 20:00, 22:00, 00:00, 02:00, 04:00 = 7 reminders.
        val o = run(mapOf("wake" to "2 pm", "sleep" to "06:00", "every" to "120"))
        assertEquals("7 a day, 16:00 to 04:00, every 120 minutes", o.items[4].second)
        val plan = waterPlans(buildSpec().defaults())
        assertEquals(1, plan.size)
        assertEquals(60, plan[0].everyMinutes)
        assertTrue(plan[0].messages[0].contains("about 180 ml"))
        assertTrue(plan[0].messages[0].contains("2.7 L"))
        val night = waterPlans(buildSpec().defaults() + mapOf("wake" to "14:00", "sleep" to "06:00", "every" to "120"))[0]
        val slots = Reminders.slotsOn(night, LocalDate.parse("2026-12-18"))
        assertEquals(LocalDateTime.parse("2026-12-19T04:00"), slots.last())
    }

    @Test fun refusesBadInput() {
        val e = assertThrows(InputError::class.java) { run(mapOf("weight" to "seventy")) }
        assertEquals("Enter a valid number for body weight (kg).", e.message)
        assertTrue(assertThrows(InputError::class.java) { run(mapOf("every" to "20")) }.message!!.contains("at least 30"))
        assertThrows(InputError::class.java) { run(mapOf("wake" to "25:00")) }
        assertThrows(InputError::class.java) { run(mapOf("sleep" to "07:00")) } // same as the wake time
        assertThrows(InputError::class.java) { run(mapOf("drunk" to "-1")) }
        assertThrows(InputError::class.java) { run(mapOf("glass" to "0")) }
        // 250 kg × 50 ml = 12,500 ml: over the 8-litre limit, refused rather than shown.
        val big = assertThrows(InputError::class.java) { run(mapOf("weight" to "250", "mlPerKg" to "50", "exercise" to "0")) }
        assertTrue(big.message!!.contains("12.5 litres"))
        // A 60-minute gap does not fit between 07:00 and 07:45.
        assertThrows(InputError::class.java) { waterPlans(buildSpec().defaults() + ("sleep" to "07:45")) }
    }
}
