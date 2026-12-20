package com.smallapps.shoppinglist

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + m) }

    @Test fun defaults() {
        // To buy: atta 1,250 + oil 3x560 = 1,680 + milk 6x220 = 1,320 + tomatoes 240 + onions 270 + dish liquid 450 = 5,210.
        // Bought: sugar 2x150 = 300 + eggs 360 = 660. Whole list 5,870, so 130 left from a 6,000 budget.
        val o = run()
        assertEquals("6 items, Rs 5,210", o.items[0].second)
        assertEquals("2 items, Rs 660", o.items[1].second)
        assertEquals("Rs 5,870", o.items[2].second)
        assertEquals("Rs 130 to spare", o.items[3].second)
        assertEquals("Grocery 2, Dairy 1, Vegetables 2, Household 1", o.items[4].second)
        assertEquals(5, o.items.size)
        // Category order, items to buy before bought ones inside a category.
        assertEquals(listOf("Atta 10 kg", "Cooking oil 1 L", "Sugar 1 kg", "Milk 1 L", "Eggs (dozen)"), o.rows.take(5).map { it[0] })
        assertEquals(listOf("Cooking oil 1 L", "3", "Grocery", "1,680", "To buy"), o.rows[1])
    }

    @Test fun overBudgetAndHidden() {
        val o = run(mapOf("budget" to "5000", "hideGot" to "true", "order" to "List order"))
        assertEquals("Rs 870 over budget", o.items[3].second)
        assertEquals(6, o.rows.size); assertEquals("Atta 10 kg", o.rows[0][0]); assertEquals("Cooking oil 1 L", o.rows[1][0])
        assertEquals("No budget set", run(mapOf("budget" to "")).items[3].second)
    }

    @Test fun missingParts() {
        val o = run(mapOf("list" to "Soap\nRice 5 kg, 2.5, , Rs. 330\nBread, , Bakery, , got"))
        // Rice 2.5 x 330 = 825; soap has no price; bread is bought with no price.
        assertEquals("2 items, Rs 825", o.items[0].second)
        assertEquals("Soap", o.items[5].second)
        assertEquals(listOf("Soap", "1", "Other", "—", "To buy"), o.rows[0])
        assertEquals("2.5", o.rows[1][1])
    }

    @Test fun allBought() {
        val o = run(mapOf("list" to "Tea, 1, Grocery, 900, got"))
        assertEquals("Nothing left", o.items[4].second); assertTrue(o.note.startsWith("Everything"))
    }

    @Test fun decimalCommaQuantity() {
        val item = parseList("Milk, 1,5, 220")[0]
        assertEquals("Milk", item.name); assertEquals(1.5, item.qty, 0.0)
        assertEquals("Other", item.category); assertEquals(220.0, item.price!!, 0.0)
        assertEquals(listOf("Milk", "1.5", "Other", "330", "To buy"), run(mapOf("list" to "Milk, 1,5, 220")).rows[0])
    }
    @Test fun bad() {
        assertThrows(InputError::class.java) { parseList("") }
        assertThrows(InputError::class.java) { parseList("Tea, 0, Grocery, 900") }
        assertThrows(InputError::class.java) { parseList("Tea, 1, Grocery, -5") }
        assertThrows(InputError::class.java) { parseList(", 1, Grocery") }
        assertThrows(InputError::class.java) { parseList("Tea, 1, Grocery, 900, extra") }
        val e = assertThrows(InputError::class.java) { run(mapOf("budget" to "abc")) }
        assertTrue(e.message!!.contains("Budget"))
    }
}
