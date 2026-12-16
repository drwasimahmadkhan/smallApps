package com.smallapps.receiptmaker

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test

class LogicTest {
    private val s = buildSpec()
    private val d = s.defaults() + ("date" to "2026-12-16")
    @Test fun defaults() {
        // 200,000 bill - 50,000 before - 125,000 now = 25,000 left. 125,000 = 1 lakh 25 thousand.
        val o = s.compute(d)
        assertEquals("Rs 125,000", o.items[0].second); assertEquals("Rupees One Lakh Twenty Five Thousand only", o.items[1].second)
        assertEquals("Balance left" to "Rs 25,000", o.items[2]); assertEquals("R-0101, 2026-12-16", o.items[3].second)
        assertEquals("RECEIPT R-0101\nBismillah Cloth House\nDate: Wednesday, 16 December 2026\n\n" +
            "Received with thanks from Mr. Kashif Mehmood the sum of Rs 125,000 (Rupees One Lakh Twenty Five Thousand only) for Wedding cloth order #57, by Bank transfer (IBFT 448812).\n\n" +
            "Whole bill: Rs 200,000\nPaid before: Rs 50,000\nThis payment: Rs 125,000\nBalance: Rs 25,000", o.text)
    }
    @Test fun words() {
        assertEquals("Zero", words(0)); assertEquals("Eleven", words(11)); assertEquals("One Hundred", words(100))
        assertEquals("Twelve Thousand Five Hundred", words(12500)); assertEquals("Ten Lakh", words(1_000_000))
        assertEquals("Two Crore Thirty Four Lakh Fifty Six Thousand Seven Hundred Eighty Nine", words(23_456_789))
        assertEquals("One Hundred Twenty Crore", words(1_200_000_000))
        assertEquals("Rupees Seven Hundred and Fifty Paisa only", rupeesInWords(700.5))
    }
    @Test fun noBill() {
        val o = s.compute(d + mapOf("bill" to "", "before" to "", "ref" to "", "method" to "Cash", "amount" to "5000"))
        assertEquals("Balance left" to "—", o.items[2]); assertEquals(true, o.text!!.endsWith("by Cash."))
        assertEquals("Fully paid", s.compute(d + ("amount" to "150000")).items[2].second)
        assertEquals("Paid extra" to "Rs 1,000", s.compute(d + ("amount" to "151000")).items[2])
    }
    @Test fun bad() {
        assertThrows(InputError::class.java) { s.compute(d + ("amount" to "0")) }
        assertThrows(InputError::class.java) { s.compute(d + ("amount" to "lots")) }
        val e = assertThrows(InputError::class.java) { s.compute(d + ("payer" to "  ")) }
        assertEquals("Write who paid you.", e.message)
        assertThrows(InputError::class.java) { s.compute(d + ("before" to "300000")) }
        assertThrows(InputError::class.java) { s.compute(d + mapOf("bill" to "", "before" to "100")) }
    }
}
