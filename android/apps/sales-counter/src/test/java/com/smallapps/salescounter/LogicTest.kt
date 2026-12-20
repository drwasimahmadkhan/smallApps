package com.smallapps.salescounter

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val s = buildSpec()
    private val d = s.defaults()

    @Test fun defaults() {
        // Chai 57 x 60 = 3,420 (12 online = 720); Samosa 30 x 40 = 1,200; Paratha 22 x 80 = 1,760; Anda paratha 14 x 150 = 2,100 online;
        // Lassi 9 x 120 = 1,080; Water 6 x 70 = 420. Total 9,980, online 2,820, cash 7,160. Drawer 2,000 + 7,160 = 9,160.
        val o = s.compute(d)
        assertEquals("9,980", o.items[0].second); assertEquals("7,160", o.items[1].second); assertEquals("2,820", o.items[2].second)
        assertEquals("138", o.items[3].second); assertEquals("Chai: 57 sold for 3,420", o.items[4].second)
        assertEquals("9,160", o.items[5].second); assertEquals("Not counted yet", o.items[6].second)
        assertEquals(listOf("Chai", "60", "57", "3,420", "34.3%"), o.rows[0])
        assertEquals(listOf("Anda paratha", "21.0%"), listOf(o.rows[1][0], o.rows[1][4]))
        assertEquals(listOf("Water bottle", "70", "6", "420", "4.2%"), o.rows[5])
    }

    @Test fun cashCheck() {
        assertEquals("Short by 160", s.compute(d + ("counted" to "9000")).items[6].second)
        assertEquals("Over by 40", s.compute(d + ("counted" to "9,200")).items[6].second)
        // 2,000 + 7,160 - 500 paid for milk = 8,660.
        val o = s.compute(d + mapOf("paidOut" to "500", "counted" to "8660"))
        assertEquals("8,660", o.items[5].second); assertEquals("Matches", o.items[6].second)
    }

    @Test fun nothingSold() {
        val o = s.compute(d + ("sales" to ""))
        assertEquals("0", o.items[0].second); assertEquals("Nothing sold yet", o.items[4].second); assertEquals("2,000", o.items[5].second)
        assertEquals(listOf("Chai", "60", "0", "0", "—"), o.rows[0])
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { parsePrices("Chai 60") }
        assertThrows(InputError::class.java) { parsePrices("Chai, 0") }
        assertThrows(InputError::class.java) { parsePrices("Chai, 60\nchai, 70") }
        val e = assertThrows(InputError::class.java) { s.compute(d + ("sales" to "Burger, 2")) }
        assertEquals("Sale line 1: \"Burger\" is not in the price list.", e.message)
        assertThrows(InputError::class.java) { s.compute(d + ("sales" to "Chai, 2.5")) }
        assertThrows(InputError::class.java) { s.compute(d + ("sales" to "Chai, 2, udhaar")) }
        assertThrows(InputError::class.java) { s.compute(d + ("counted" to "nine thousand")) }
        assertThrows(InputError::class.java) { s.compute(d + ("paidOut" to "50000")) }
    }

    @Test fun groupedNumbersAreRead() {
        val prices = parsePrices("Biryani deg, 12,500\nChai, 60")
        assertEquals(12500.0, prices[0].price, 0.0)
        val sales = parseSales("Chai, 1,200, online", prices)
        assertEquals(1200, sales[0].qty); assertTrue(sales[0].online)
    }
}
