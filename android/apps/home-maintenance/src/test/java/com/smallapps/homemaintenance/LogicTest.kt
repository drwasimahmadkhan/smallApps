package com.smallapps.homemaintenance

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test
import java.time.LocalDate

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("today" to "2026-12-16") + m) }

    @Test fun due() {
        // AC 10 Apr + 6 months = 10 Oct (21 + 30 + 16 = 67 days late); geyser 15 Nov 2025 + 1 year = 15 Nov 2026 (31 days);
        // solar 15 Nov + 1 month = 15 Dec (1 day). Within 30 days: UPS 20 Dec, tank and filter 1 Jan 2027.
        val o = run()
        assertEquals("AC service (67 days), Geyser service (31 days), Solar panel cleaning (1 day)", o.items[0].second)
        assertEquals("UPS battery water check (2026-12-20), Water tank cleaning (2027-01-01), Water filter cartridges (2027-01-01)", o.items[1].second)
        assertEquals("UPS battery water check, Sunday, 20 December 2026", o.items[3].second)
    }

    @Test fun money() {
        // Now: 3,500 + 2,500 + 1,000 + 0 + 4,000 + 1,800 = 12,800 for 6 jobs.
        // Year: AC 2 x 3,500 + tank 2 x 4,000 + geyser 2,500 + filter 4 x 1,800 + solar 12 x 1,000 + generator 2 x 2,200 + extinguisher 1,500 = 42,600 = 3,550 a month.
        val o = run()
        assertEquals("Rs 12,800 for 6 jobs overdue or due soon", o.items[2].second)
        assertEquals("Rs 42,600 (about Rs 3,550 a month)", o.items[4].second)
        assertEquals(listOf("AC service", "2026-04-10", "6 months", "2026-10-10", "67 days late", "3,500"), o.rows[0])
        assertEquals(listOf("Fire extinguisher refill", "2026-03-01", "1 year", "2027-03-01", "in 75 days", "1,500"), o.rows[7])
    }

    @Test fun intervals() {
        assertEquals(26.0, parseEvery("2 weeks", "x").perYear(), 1e-9)
        assertEquals(LocalDate.of(2027, 2, 28), parseEvery("every 1 month", "x").after(LocalDate.of(2027, 1, 31)))
        val o = run(mapOf("jobs" to "Gutter cleaning, 2026-12-16, 1 year", "ahead" to "7"))
        assertEquals("Nothing", o.items[0].second); assertEquals("Nothing", o.items[1].second); assertEquals("Rs 0 for 0 jobs overdue or due soon", o.items[2].second)
    }

    @Test fun badInput() {
        val today = LocalDate.of(2026, 12, 16)
        assertThrows(InputError::class.java) { parseJobs("AC service, 2026-04-10", today) }
        assertThrows(InputError::class.java) { parseJobs("AC service, 2026-04-10, often, 3500", today) }
        assertThrows(InputError::class.java) { parseJobs("AC service, 2026-04-10, 6 months, -5", today) }
        assertThrows(InputError::class.java) { parseJobs("AC service, 2027-04-10, 6 months", today) }
        assertThrows(InputError::class.java) { run(mapOf("ahead" to "0")) }
        val e = assertThrows(InputError::class.java) { parseJobs("", today) }
        assertEquals("Add at least one job, like \"AC service, 2026-04-10, 6 months, 3500\".", e.message)
    }

    @Test fun groupedCostIsRead() {
        assertEquals(3500.0, parseJobs("AC service, 2026-04-10, 6 months, 3,500", LocalDate.of(2026, 12, 16))[0].cost, 0.0)
        assertEquals(12000.0, parseJobs("Roof sealing, 2026-04-10, 1 year, Rs 12,000", LocalDate.of(2026, 12, 16))[0].cost, 0.0)
    }
}
