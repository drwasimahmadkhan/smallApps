package com.smallapps.invoicemakermobile

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test

class LogicTest {
    private val s = buildSpec()
    private val d = s.defaults() + ("date" to "2026-12-16")
    @Test fun defaults() {
        // 6 x 4,500 = 27,000; 8 x 800 = 6,400; 18,500; 3 x 2,500 = 7,500 -> 59,400. 5% off = 2,970 -> 56,430.
        // 16% tax = 9,028.80 -> total 65,458.80; less 20,000 advance = 45,458.80. Due 15 days after 16 Dec = 31 Dec.
        val o = s.compute(d)
        assertEquals("Balance due" to "Rs 45,458.80", o.items[0]); assertEquals("Rs 65,458.80", o.items[1].second)
        assertEquals("Rs 59,400", o.items[2].second); assertEquals("Rs 2,970", o.items[3].second); assertEquals("Rs 9,028.80", o.items[4].second)
        assertEquals("Thursday, 31 December 2026", o.items[5].second)
        assertEquals(listOf("1", "Wiring per room", "6", "4,500", "27,000"), o.rows[0])
        assertEquals(true, o.text!!.startsWith("INVOICE INV-0042\nFrom: Hassan Electric Works, 0321-5550101\nTo: Al-Noor Apartments\nDate: 2026-12-16   Due: 2026-12-31"))
        assertEquals(true, o.text!!.contains("Discount 5%: -Rs 2,970\n")); assertEquals(true, o.text!!.endsWith("Balance due: Rs 45,458.80"))
    }
    @Test fun noTaxOverpaid() {
        val o = s.compute(d + mapOf("items" to "Tuition, 1, 8000", "discount" to "0", "tax" to "0", "advance" to "10000"))
        assertEquals("Credit to customer" to "Rs 2,000", o.items[0]); assertEquals(false, o.text!!.contains("Sales tax")); assertEquals(false, o.text!!.contains("Discount"))
    }
    @Test fun fractions() {
        // 2.5 kg x 333.33 = 833.325 -> 833.33.
        val i = parseItems("Wire, cable, 2.5, 333.33")
        assertEquals("Wire, cable", i[0].desc); assertEquals(833.33, i[0].amount, 1e-9); assertEquals("833.33", money(i[0].amount))
    }
    @Test fun bad() {
        val e = assertThrows(InputError::class.java) { parseItems("Wiring, 6, 4, 500") }   // a space split the rate
        assertEquals("Item line 1: don't put commas inside numbers. Write 4500, not 4,500.", e.message)
        assertThrows(InputError::class.java) { parseItems("Wiring, 6") }
        assertThrows(InputError::class.java) { parseItems("Wiring, 0, 4500") }
        assertThrows(InputError::class.java) { parseItems("") }
        assertThrows(InputError::class.java) { s.compute(d + ("tax" to "120")) }
        assertThrows(InputError::class.java) { s.compute(d + ("due" to "2.5")) }
    }

    @Test fun groupedRateIsRead() {
        val i = parseItems("Wiring, 6, 4,500\nFan fitting, kitchen, 2, 1,25,000")
        assertEquals(6.0, i[0].qty, 0.0); assertEquals(4500.0, i[0].rate, 0.0)
        assertEquals("Fan fitting, kitchen", i[1].desc); assertEquals(125000.0, i[1].rate, 0.0)
    }
}
