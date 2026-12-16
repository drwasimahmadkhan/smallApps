package com.smallapps.kidsrewardstars

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("today" to "2026-12-16") + m) }

    @Test fun totals() {
        // Ali: 6 Dec 2 + 1 = 3 (before this week); 10 Dec 1 + 2 + 3 = 6; 11 Dec 1 - 2 = -1; 12 Dec 2 + 2 + 1 = 5; 15 Dec 1 + 2 + 2 = 5.
        // Earned 18, this week 15, claimed ice cream 10, balance 8, 2 short of the next ice cream.
        // Sara: 2 + 5 + 8 + 3 + 3 = 21, all this week; she can claim ice cream or the cartoon hour; park trip needs 9 more.
        val o = run()
        assertEquals(listOf("Ali", "15", "18", "10", "8", "Ice cream: 2 more"), o.rows[0])
        assertEquals(listOf("Sara", "21", "21", "0", "21", "Park trip: 9 more"), o.rows[1])
        assertEquals("Sara, 21 stars", o.items[0].second)
        assertEquals("36 for 2 children", o.items[1].second)
        assertEquals("Sara: Ice cream, Extra cartoon hour", o.items[2].second)
    }

    @Test fun tasks() {
        // Namaz this week: Ali 3 + 2, Sara 5 = 10 times; brush teeth only 7. Fighting cost 2 stars.
        val o = run()
        assertEquals("Namaz (10 times)", o.items[3].second); assertEquals("2", o.items[4].second)
        assertEquals("Ali        *************** 15", o.text!!.lines()[0])
    }

    @Test fun claimsNeedStars() {
        val e = assertThrows(InputError::class.java) { run(mapOf("log" to "2026-12-15, Ali, Homework\n2026-12-16, Ali, claimed Ice cream")) }
        assertEquals("Ali had only 2 stars on 2026-12-16, not enough for Ice cream (10).", e.message)
        // Names match without case: 5 x homework = 10 stars, then the ice cream uses all 10.
        val o = run(mapOf("log" to "2026-12-15, ali, Homework x5\n2026-12-16, Ali, claimed ice cream"))
        assertEquals(listOf("Ali", "10", "10", "10", "0", "Ice cream: 10 more"), o.rows[0])
    }

    @Test fun badInput() {
        assertThrows(InputError::class.java) { run(mapOf("log" to "2026-12-15, Ali, Swimming")) }
        assertThrows(InputError::class.java) { run(mapOf("log" to "2026-12-15, Ali")) }
        assertThrows(InputError::class.java) { run(mapOf("log" to "2026-12-15, Ali, Homework x50")) }
        assertThrows(InputError::class.java) { run(mapOf("tasks" to "Homework, 0")) }
        assertThrows(InputError::class.java) { run(mapOf("rewards" to "Toy, -5")) }
        assertThrows(InputError::class.java) { run(mapOf("log" to "2026-12-20, Ali, Homework")) }
    }
}
