package com.smallapps.quotationmakermobile

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test
import java.time.LocalDate

class LogicTest {
    private val s = buildSpec()
    private val d = s.defaults() + ("date" to "2026-12-16")

    @Test fun defaults() {
        // 3 x 18,500 = 55,500; 64,000; 48 x 210 = 10,080; 12,000 -> 141,580. 5% = 7,079 -> 134,501 + 2,500 delivery = 137,001.
        // 16 Dec + 15 days = 31 Dec.
        val o = s.compute(d)
        assertEquals("Rs 137,001", o.items[0].second); assertEquals("Rs 7,079", o.items[1].second); assertEquals("31 December 2026", o.items[2].second)
        val expected = """
            QUOTATION
            Al-Noor Aluminium & Glass

            To: Mr. Tariq Mehmood
            Date: 16 December 2026
            Valid until: 31 December 2026

            1. Aluminium window 4x4 ft
               3 x 18,500 = 55,500
            2. Sliding door 6x7 ft
               1 x 64,000 = 64,000
            3. Glass 5 mm (per sq ft)
               48 x 210 = 10,080
            4. Fitting and labour
               1 x 12,000 = 12,000

            Subtotal: Rs 141,580
            Discount 5%: -Rs 7,079
            Delivery and other charges: Rs 2,500
            TOTAL: Rs 137,001
            Rupees one lakh thirty-seven thousand one only

            Terms: 50% advance, balance on fitting.
        """.trimIndent()
        assertEquals(expected, o.text)
    }

    @Test fun withTax() {
        // 18% on 134,501 = 24,210.18 -> 24,210. Total 134,501 + 24,210 + 2,500 = 161,211.
        val q = quote(parseLines(buildSpec().defaults()["items"]), 5.0, 18.0, 2500.0, LocalDate.of(2026, 12, 16), 15)
        assertEquals(141580L, q.subtotal); assertEquals(24210L, q.tax); assertEquals(161211L, q.total)
        val o = s.compute(d + mapOf("tax" to "18", "terms" to ""))
        assertEquals(true, o.text!!.contains("Sales tax 18%: Rs 24,210\n")); assertEquals(true, o.text!!.endsWith("Rupees one lakh sixty-one thousand two hundred eleven only"))
    }

    @Test fun words() {
        assertEquals("twelve lakh fifty thousand", inWords(1_250_000))
        assertEquals("one crore one hundred five", inWords(10_000_105))
        assertEquals("ninety-nine", inWords(99)); assertEquals("zero", inWords(0))
        assertEquals("one hundred twenty-three crore forty-five lakh sixty-seven thousand eight hundred ninety", inWords(1_234_567_890))
    }

    @Test fun roundsLines() {
        // 12.5 sq ft x 210.40 = 2,630; 3 x 99.99 = 299.97 -> 300. No discount or delivery lines when they are zero.
        val o = s.compute(d + mapOf("items" to "Glass, 12.5, 210.40\nClips, 3, 99.99", "discount" to "0", "delivery" to "0"))
        assertEquals("Rs 2,930", o.items[0].second)
        assertEquals(false, o.text!!.contains("Discount")); assertEquals(true, o.text!!.contains("   12.5 x 210.4 = 2,630\n"))
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { parseLines("Door, 1") }
        assertThrows(InputError::class.java) { parseLines("Door, 0, 500") }
        assertThrows(InputError::class.java) { parseLines("Door, one, 500") }
        assertThrows(InputError::class.java) { parseLines("") }
        assertThrows(InputError::class.java) { s.compute(d + ("discount" to "120")) }
        val e = assertThrows(InputError::class.java) { s.compute(d + ("customer" to " ")) }
        assertEquals("Enter the customer's name.", e.message)
        assertThrows(InputError::class.java) { s.compute(d + ("items" to "Plaza, 1000, 999999999")) }
        assertThrows(InputError::class.java) { s.compute(d + ("valid" to "0")) }
    }

    @Test fun groupedRateIsRead() {
        val l = parseLines("Sliding door 6x7 ft, 1, 64,000")[0]
        assertEquals(1.0, l.qty, 0.0); assertEquals(64000.0, l.rate, 0.0)
    }
}
