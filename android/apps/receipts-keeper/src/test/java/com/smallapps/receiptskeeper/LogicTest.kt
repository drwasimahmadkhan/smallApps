package com.smallapps.receiptskeeper

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test
import java.time.LocalDate

class LogicTest {
    private val s = buildSpec()
    private val today = LocalDate.of(2026, 12, 16)
    private fun run(m: Map<String, String> = emptyMap()) = s.compute(s.defaults() + ("today" to "2026-12-16") + m)

    // Total 85,000 + 14,350 + 165,000 + 72,000 + 6,500 = 342,850; December 85,000 + 14,350 = 99,350.
    // Warranties: phone to 9 Dec 2027, fridge to 19 Jan 2027 (34 days away, inside 60), washer to 4 Mar 2027 (78 days): 322,000.
    // Returns: phone by 17 Dec (tomorrow); jacket's 14 days ended 12 Dec.
    @Test fun defaults() {
        val o = run()
        assertEquals("5, Rs 342,850 in all", o.items[0].second); assertEquals("Rs 99,350", o.items[1].second)
        assertEquals("3 items worth Rs 322,000", o.items[2].second)
        assertEquals("Refrigerator (in 34 days)", o.items[3].second)
        assertEquals("Phone by 2026-12-17 (tomorrow)", o.items[4].second)
        assertEquals(listOf("2026-12-10", "Hafeez Centre", "Phone", "85,000", "To 2027-12-09", "2026-12-17", "IMG_20261210_1432"), o.rows[0])
        assertEquals(listOf("2026-11-28", "Outfitters", "Jacket", "6,500", "None", "Closed", "—"), o.rows[2])
        assertEquals("2025-03-05", o.rows[4][0])
    }

    @Test fun warrantyDates() {
        val r = parseReceipts("2026-01-31, Shop, Iron, 5000, 1, 7", today)[0]
        assertEquals(LocalDate.of(2026, 2, 27), r.warrantyEnds) // 31 Jan + 1 month = 28 Feb, minus a day
        assertEquals(LocalDate.of(2026, 2, 7), r.returnBy)
        assertEquals(null, parseReceipts("2026-01-31, Shop, Bread, 200", today)[0].warrantyEnds)
    }

    @Test fun searchAndWindow() {
        assertEquals("1 match, Rs 14,350", run(mapOf("search" to "imtiaz")).items[5].second)
        assertEquals(1, run(mapOf("search" to "IMG_2026012")).rows.size)
        assertEquals("Refrigerator (in 34 days), Washing machine (in 78 days)", run(mapOf("soon" to "90")).items[3].second)
        assertEquals("None in the next 10 days", run(mapOf("soon" to "10")).items[3].second)
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { run(mapOf("receipts" to "")) }
        assertThrows(InputError::class.java) { parseReceipts("2026-12-20, Shop, TV, 50000", today) } // after today
        val c = assertThrows(InputError::class.java) { parseReceipts("2026-12-10, Shop, TV, 85, 000", today) } // a space after the comma shifts columns
        assertEquals("Receipt 1: \"85,000\" looks like an amount with a comma. Write it without commas, like 85000.", c.message)
        assertThrows(InputError::class.java) { parseReceipts("2026-12-10, Shop, TV, -5", today) }
        assertThrows(InputError::class.java) { parseReceipts("2026-12-10, Shop, TV", today) }
        val e = assertThrows(InputError::class.java) { parseReceipts("2026-12-10, Shop, TV, 5000, two", today) }
        assertEquals("Enter a valid number for Warranty months on receipt 1.", e.message)
    }

    @Test fun groupedAmountIsRead() {
        val r = parseReceipts("2026-12-10, Hafeez Centre, Phone, 85,000, 12, 7", today)[0]
        assertEquals(85000.0, r.amount, 0.0); assertEquals(12, r.warrantyMonths); assertEquals(7, r.returnDays)
        assertEquals(185000.0, parseReceipts("2026-12-10, Shop, TV, 1,85,000", today)[0].amount, 0.0)
    }
}
