package com.smallapps.pricelist

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test

class LogicTest {
    private val s = buildSpec()
    private val d = s.defaults() + ("date" to "2026-12-16")
    @Test fun defaults() {
        // +5% then nearest 5: 1,850 -> 1,942.5 -> 1,945; 165 -> 173.25 -> 175; 380 -> 399 -> 400; 560 -> 588 -> 590;
        // 220 -> 231 -> 230; 240 -> 252 -> 250; 420 -> 441 -> 440. Old 3,835, new 4,030: +5.1%.
        val o = s.compute(d)
        assertEquals("7", o.items[0].second); assertEquals("+5.1%", o.items[1].second)
        assertEquals("Sugar (kg), Rs 175", o.items[2].second); assertEquals("Atta (10 kg), Rs 1,945", o.items[3].second)
        assertEquals(listOf("Atta (10 kg)", "1,850", "1,945", "+95"), o.rows[0]); assertEquals(listOf("Milk (litre)", "220", "230", "+10"), o.rows[4])
        assertEquals("Madina General Store\nPrice list, Wednesday, 16 December 2026\n\nGROCERIES\nAtta (10 kg): Rs 1,945", o.text!!.lines().take(5).joinToString("\n"))
        assertEquals(true, o.text!!.contains("\nDAIRY\nMilk (litre): Rs 230\n")); assertEquals(true, o.text!!.endsWith("To order: 0300-1234567"))
    }
    @Test fun sale() {
        // -10%, nearest 10: 1,850 -> 1,665 -> 1,670 (166.5 rounds up); 165 -> 148.5 -> 150.
        assertEquals(1670.0, newPrice(1850.0, -10.0, 10.0), 0.0); assertEquals(150.0, newPrice(165.0, -10.0, 10.0), 0.0)
        assertEquals(10.0, newPrice(20.0, -50.0, 100.0), 0.0)
        val o = s.compute(d + mapOf("change" to "0", "round" to "1", "phone" to ""))
        assertEquals("+0.0%", o.items[1].second); assertEquals(false, o.text!!.contains("To order"))
    }
    @Test fun parsing() {
        val l = parseList("Atta, 1,850, 10 kg\nPen, 30")
        assertEquals(1850.0, l[0].price!!, 0.0); assertEquals("10 kg", l[0].unit); assertEquals(null, l[1].unit)
    }
    @Test fun bad() {
        assertThrows(InputError::class.java) { parseList("Eggs, 420, 12") }
        assertThrows(InputError::class.java) { parseList("Eggs") }
        assertThrows(InputError::class.java) { parseList("# Only a heading") }
        assertThrows(InputError::class.java) { parseList("Milk, 220\nmilk, 230") }
        assertThrows(InputError::class.java) { parseList("Milk, 0, litre") }
        val e = assertThrows(InputError::class.java) { s.compute(d + ("change" to "-95")) }
        assertEquals("Change must be at least -90.", e.message)
    }

    @Test fun lakhGroupedPriceIsRead() {
        // Thousands grouping worked before; lakh grouping (1,25,000) was refused by the app's own check.
        val l = parseList("Rice bag, 1,25,000, bag\nAtta,1,850,10 kg")
        assertEquals(125000.0, l[0].price!!, 0.0); assertEquals("bag", l[0].unit)
        assertEquals(1850.0, l[1].price!!, 0.0); assertEquals("10 kg", l[1].unit)
    }
}
