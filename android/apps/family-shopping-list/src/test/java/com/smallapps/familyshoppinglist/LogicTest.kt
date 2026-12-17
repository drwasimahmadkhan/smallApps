package com.smallapps.familyshoppinglist

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + m) }

    @Test fun defaults() {
        // To buy: atta 1,250 + oil 3 x 560 = 1,680 + milk 6 x 220 = 1,320 + tomatoes 2 x 120 = 240 + milk 2 x 220 = 440 + shampoo 650 = 5,580 (6 items).
        // Bought: eggs 360 (Sara) + sugar 2 x 150 = 300 (Bilal) = 660. Whole list 6,240, which is 240 over the 6,000 budget.
        // Bilal still buys atta, oil, milk = 1,250 + 1,680 + 440 = 3,370; Sara milk + shampoo = 1,970; anyone tomatoes 240.
        val o = run()
        assertEquals("6 items, Rs 5,580", o.items[0].second)
        assertEquals("2 items, Rs 660", o.items[1].second)
        assertEquals("Bilal 3 items Rs 3,370; Sara 2 items Rs 1,970; Anyone 1 item Rs 240", o.items[2].second)
        assertEquals("Milk 1 L: Sara 6, Ammi 2", o.items[3].second)
        assertEquals("Bilal Rs 300; Sara Rs 360", o.items[4].second)
        assertEquals("Rs 240 over budget", o.items[5].second)
        assertEquals("Still to buy:\nBilal: Atta 10 kg × 1, Cooking oil 1 L × 3, Milk 1 L × 2\nSara: Milk 1 L × 6, Shampoo × 1\nAnyone: Tomatoes 1 kg × 2", o.text)
        assertEquals(listOf("Sugar 1 kg", "2", "Ammi", "Bilal", "300", "Got"), o.rows[3])
    }

    @Test fun onePersonsView() {
        // Sara sees her own items (to buy first, then bought) and the ones anyone can pick up.
        val o = run(mapOf("view" to "sara"))
        assertEquals(listOf("Milk 1 L", "Shampoo", "Eggs (dozen)", "Tomatoes 1 kg"), o.rows.map { it[0] })
        assertEquals("Still to buy:\nSara: Milk 1 L × 6, Shampoo × 1\nAnyone: Tomatoes 1 kg × 2", o.text)
        assertEquals("For Sara" to "2 items to buy, Rs 1,970, plus 1 item anyone can get", o.items[6])
    }

    @Test fun noPricesNoBudget() {
        val o = run(mapOf("list" to "Bread, , Ali\nButter, 2, Ali, anyone, Rs 300, got", "budget" to ""))
        assertEquals("1 item, Rs 0", o.items[0].second); assertEquals("1 item, Rs 600", o.items[1].second)
        assertEquals("No budget set", o.items[5].second); assertEquals("Bread", o.items[6].second)
        assertEquals("None", o.items[3].second); assertEquals("Anyone Rs 600", o.items[4].second)
    }

    @Test fun allBought() {
        val o = run(mapOf("list" to "Soap, 2, Ammi, Bilal, 80, got"))
        assertEquals("Nothing left to buy.", o.text); assertEquals("Nothing left", o.items[2].second); assertEquals("Rs 5,840 to spare", o.items[5].second)
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { parseNeeds("") }
        assertThrows(InputError::class.java) { parseNeeds("Atta") }
        assertThrows(InputError::class.java) { parseNeeds("Atta, two, Ammi") }
        assertThrows(InputError::class.java) { parseNeeds("Atta, 1, , Bilal") }
        assertThrows(InputError::class.java) { parseNeeds("Atta, -1, Ammi") }
        assertThrows(InputError::class.java) { parseNeeds("Atta, 1, Ammi, Bilal, cheap") }
        val e = assertThrows(InputError::class.java) { run(mapOf("view" to "Zain")) }
        assertTrue(e.message!!.contains("Bilal, Sara, Anyone"))
        assertThrows(InputError::class.java) { run(mapOf("budget" to "lots")) }
    }

    @Test fun groupedPricesAreRead() {
        val n = parseNeeds("Atta 20 kg, 1, Ammi, Bilal, 2,450\nRice bag, 1, Abbu, Anyone, Rs 1,25,000, got")
        assertEquals(2450.0, n[0].price!!, 0.0); assertEquals("Bilal", n[0].buyer)
        assertEquals(125000.0, n[1].price!!, 0.0); assertTrue(n[1].got)
    }
}
