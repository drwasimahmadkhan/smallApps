package com.smallapps.packingchecklist

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + m) }

    @Test fun coldTripForTwo() {
        // 5 days, 2 people, no washing: shirts 5x2 = 10, trousers 3x2 = 6, underwear 6x2 = 12, socks 10, sleepwear 2, toothbrush 2,
        // soap 1, charger 1, CNIC 2, medicines 1, cash 1 = 48. Cold: jacket 2, sweaters 2x2 = 4, thermals 4, caps 2, lip balm 1, shoes 2 = 15.
        // Own items: glasses 1 + dry fruit 2 = 3. 19 lines, 66 pieces.
        val o = run(mapOf("packed" to "1-3, 12"))
        assertEquals("4 of 19 (21%)", o.items[0].second)
        assertEquals("15", o.items[1].second)
        assertEquals("4. Socks (pairs)", o.items[2].second)
        assertEquals("5 days", o.items[3].second)
        assertEquals("66", o.items[4].second)
        assertEquals(listOf("3", "Underwear", "12", "Packed"), o.rows[2])
        assertEquals(listOf("13", "Sweater", "4", "To pack"), o.rows[12])
        assertEquals(listOf("19", "Dry fruit for the road", "2", "To pack"), o.rows[18])
    }

    @Test fun laundryCapsClothes() {
        // 10 days with washing -> clothes for 4: shirts 4, trousers 2, underwear 5, socks 4 for one person.
        val l = packingList("City / work trip", 10, 1, true)
        assertEquals(listOf(4, 2, 5, 4), l.take(4).map { it.qty })
        assertEquals(15, l.size)
        assertEquals("4 days (washing on the way)", run(mapOf("trip" to "City / work trip", "days" to "10", "people" to "1", "laundry" to "true")).items[3].second)
    }

    @Test fun umrahAndWedding() {
        val u = packingList("Umrah", 7, 3, false)
        assertEquals(Pack("Ihram (men) or loose abaya (women)", 6), u[11])
        assertEquals(Pack("Umbrella for the sun", 1), u.last())
        assertEquals(Pack("Outfit for each function", 6), packingList("Wedding / family visit", 4, 2, false)[11])
    }

    @Test fun allPacked() {
        val o = run(mapOf("trip" to "Hot weather / beach", "days" to "1", "people" to "1", "extra" to "", "packed" to "1-17"))
        assertEquals("All packed, have a safe trip", o.items[2].second); assertEquals("1 day", o.items[3].second)
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { run(mapOf("days" to "0")) }
        assertThrows(InputError::class.java) { run(mapOf("people" to "2.5")) }
        assertThrows(InputError::class.java) { run(mapOf("packed" to "20")) }
        assertThrows(InputError::class.java) { parseExtras("Gifts, -1") }
        val e = assertThrows(InputError::class.java) { parseTicks("abc", 5) }
        assertTrue(e.message!!.contains("abc"))
    }
}
