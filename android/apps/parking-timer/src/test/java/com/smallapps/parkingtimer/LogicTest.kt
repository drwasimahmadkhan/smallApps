package com.smallapps.parkingtimer

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test

class LogicTest {
    private val s = buildSpec()
    private fun run(m: Map<String, String> = emptyMap()) = s.compute(s.defaults() + m)

    // Parked 14:05 with 1 h (to 15:05); at 15:00 Rs 50 at Rs 50/h buys 60 min more, counted from 15:05, so paid to 16:05.
    // Longest stay 3 h ends 17:05, later than 16:05. At 15:20: 45 min left; alarm 10 min earlier at 15:55. Rs 100 for 2 h.
    @Test fun defaults() {
        val o = run()
        assertEquals("4:05 pm", o.items[0].second); assertEquals("45 min left, until 4:05 pm", o.items[1].second)
        assertEquals("3:55 pm (10 min to walk back)", o.items[2].second); assertEquals("5:05 pm", o.items[3].second)
        assertEquals("Rs 100 for 2 h", o.items[4].second)
        assertEquals(listOf("3:00 pm", "1 h", "50", "4:05 pm"), o.rows[1])
    }

    @Test fun topUpAndLimits() {
        // Leaving 16:45: 40 min more after 16:05 = 40 x 50 / 60 = Rs 33.3, so about Rs 34.
        assertEquals("40 min more, about Rs 34", run(mapOf("leave" to "4:45 pm")).items[5].second)
        assertEquals("You may stay only until 5:05 pm (longest stay 3 h)", run(mapOf("leave" to "18:00")).items[5].second)
        assertEquals("Nothing more: you are paid until 4:05 pm", run(mapOf("leave" to "16:00")).items[5].second)
        assertEquals("Over by 25 min since 4:05 pm: move the car or pay now", run(mapOf("now" to "16:30")).items[1].second)
        // Free from 16:00: paid time reaches it, so nothing more is due and the 3-hour limit is not enforced after 16:00.
        val free = run(mapOf("freeAfter" to "16:00"))
        assertEquals("Covered: the meter is free from 4:00 pm", free.items[1].second); assertEquals("No alarm needed", free.items[2].second)
    }

    @Test fun gapsAndMidnight() {
        // 30 min from 14:05 runs out at 14:35; the next payment at 15:00 starts then, leaving a 25-minute unpaid gap.
        val o = run(mapOf("payments" to "14:05, 30 min\n15:00, 1 h", "now" to "15:10"))
        assertEquals("4:00 pm", o.items[0].second); assertEquals("Unpaid gap" to "2:35 pm to 3:00 pm", o.items[5])
        val night = run(mapOf("parked" to "23:30", "payments" to "23:30, 2 h", "now" to "00:15", "maxStay" to "0"))
        assertEquals("1 h 15 min left, until 1:30 am (next day)", night.items[1].second); assertEquals("No limit", night.items[3].second)
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { run(mapOf("payments" to "")) }
        assertThrows(InputError::class.java) { run(mapOf("payments" to "14:05, 2 days")) }
        assertThrows(InputError::class.java) { run(mapOf("payments" to "14:05, Rs 50", "rate" to "0")) }
        assertThrows(InputError::class.java) { run(mapOf("now" to "25:10")) }
        assertThrows(InputError::class.java) { run(mapOf("maxStay" to "30")) }
        assertThrows(InputError::class.java) { run(mapOf("rate" to "1,5")) }
        assertThrows(InputError::class.java) { run(mapOf("payments" to "14:00, 1 h")) } // 5 minutes before parking would mean the next day
        assertThrows(InputError::class.java) { run(mapOf("now" to "14:00")) }
        val e = assertThrows(InputError::class.java) { run(mapOf("parked" to "2pm")) }
        assertEquals("Write the parking time like 14:20 or 2:20 pm.", e.message)
    }
    @Test fun groupedRupeesAreRead() {
        // "Rs 1,200" used to split into "Rs 1" and "200", so the payment was refused. At Rs 600 an hour it buys 120 minutes.
        val p = parsePayments("14:05, Rs 1,200", 14 * 60 + 5, 600.0)[0]
        assertEquals(1200.0, p.rupees, 0.0); assertEquals(120, p.minutes)
    }
}
