package com.smallapps.expensebook

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test
import java.time.LocalDate

class LogicTest {
    private val s = buildSpec()
    private val d = s.defaults() + mapOf("today" to "2026-12-16", "month" to "2026-12")

    @Test fun december() {
        // Dec: 60,000 + 23,450 + 90,000 + 2,500 + 1,800 + 3,200 + 4,500 + 2,100 = 187,550. Nov: 60,000 + 19,800 + 90,000 + 4,100 + 3,900 = 177,800.
        // Up 9,750 = 5.48%. 16 days so far: 187,550 / 16 = 11,721.9. Repairs (4,500) has no budget. Salaries share 90,000 / 187,550 = 47.99%.
        val o = s.compute(d)
        assertEquals("Spent in December 2026", o.items[0].first); assertEquals("187,550", o.items[0].second)
        assertEquals("177,800 (up 9,750, 5.5%)", o.items[1].second)
        assertEquals("Daily average over 16 days", o.items[2].first); assertEquals("11,722", o.items[2].second)
        assertEquals("None", o.items[3].second); assertEquals("4,500", o.items[4].second)
        assertEquals("90,000, Salaries on 2026-12-05 (3 staff)", o.items[5].second); assertEquals("8", o.items[6].second)
        assertEquals(listOf("Salaries", "90,000", "90,000", "0", "48.0%"), o.rows[0])
        assertEquals(listOf("Electricity", "23,450", "25,000", "1,550", "12.5%"), o.rows[2])
        assertEquals(listOf("Transport", "5,700", "8,000", "2,300", "3.0%"), o.rows[3])
        assertEquals(listOf("Repairs", "4,500", "—", "—", "2.4%"), o.rows[4])
        assertEquals(listOf("Tea & food", "3,900", "6,000", "2,100", "2.1%"), o.rows[5])
    }

    @Test fun pastMonthUsesAllDays() {
        // November has 30 days: 177,800 / 30 = 5,926.7. Nothing recorded in October.
        val o = s.compute(d + ("month" to "2026-11"))
        assertEquals("177,800", o.items[0].second); assertEquals("No expenses recorded", o.items[1].second); assertEquals("5,927", o.items[2].second)
    }

    @Test fun overBudget() {
        val o = s.compute(d + ("budgets" to "Transport, 5000\nMarketing, 10000"))
        assertEquals("Transport by 700", o.items[3].second); assertEquals("181,850", o.items[4].second)
        assertEquals(listOf("Transport", "5,700", "5,000", "Over by 700", "3.0%"), o.rows[3])
        assertEquals(listOf("Marketing", "0", "10,000", "10,000", "0.0%"), o.rows.last())
    }

    @Test fun categoriesIgnoreCase() {
        val e = parseExpenses("2026-12-01, Rent, 100\n2026-12-02, rent, 50, part, paid", LocalDate.of(2026, 12, 16))
        assertEquals(listOf("Rent", "Rent"), e.map { it.category }); assertEquals("part, paid", e[1].note)
    }

    @Test fun bad() {
        val today = LocalDate.of(2026, 12, 16)
        assertThrows(InputError::class.java) { parseExpenses("2026-12-01, Rent", today) }
        assertThrows(InputError::class.java) { parseExpenses("2026-12-01, Rent, -100", today) }
        assertThrows(InputError::class.java) { parseExpenses("2026-12-01, Rent, 1O0", today) }
        val e = assertThrows(InputError::class.java) { parseExpenses("2026-12-20, Rent, 100", today) }
        assertEquals("Line 1: the date is after today.", e.message)
        assertThrows(InputError::class.java) { s.compute(d + ("month" to "2026-13")) }
        assertThrows(InputError::class.java) { s.compute(d + ("month" to "December")) }
        assertThrows(InputError::class.java) { s.compute(d + ("month" to "2027-01")) }
        assertThrows(InputError::class.java) { parseBudgets("Rent, 1\nrent, 2") }
    }

    @Test fun groupedAmountsAreRead() {
        val e = parseExpenses("2026-12-05, Salaries, 1,20,000, 3 staff, December", LocalDate.of(2026, 12, 16))[0]
        assertEquals(120000.0, e.amount, 0.0); assertEquals("3 staff, December", e.note)
        assertEquals(60000.0, parseBudgets("Rent, 60,000")["rent"]!!.second, 0.0)
    }
}
