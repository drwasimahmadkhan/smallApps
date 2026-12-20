package com.smallapps.recipebook

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test

class LogicTest {
    private val s = buildSpec()
    private val d = s.defaults()

    @Test fun karahiForSix() {
        // Written for 4, cooking for 6: x 1.5. 1 kg -> 1 1/2 kg, 1/2 cup -> 3/4 cup, 1 1/2 tsp -> 2 1/4 tsp, 6 chillies -> 9.
        val o = s.compute(d)
        assertEquals("3", o.items[0].second)
        assertEquals("Chicken Karahi for 6 (written for 4, amounts × 1.5)", o.items[1].second)
        assertEquals("8, 1 to taste", o.items[2].second)
        assertEquals(listOf("1 1/2", "kg", "chicken"), o.rows[0]); assertEquals(listOf("6", "", "tomatoes"), o.rows[1])
        assertEquals(listOf("3/4", "cup", "oil"), o.rows[2]); assertEquals(listOf("2 1/4", "tsp", "salt"), o.rows[4])
        assertEquals(listOf("9", "", "green chillies"), o.rows[5]); assertEquals(listOf("to taste", "", "fresh coriander"), o.rows[7])
        assertEquals(4, o.text!!.lines().size); assertEquals("4. Garnish with coriander.", o.text!!.lines()[3])
    }

    @Test fun kheerScaledDown() {
        // Written for 6. For 3 (x 1/2): 1/2 litre milk, 1/8 cup rice, 1/4 cup sugar, 2 cardamoms, 1 tbsp almonds.
        val o = s.compute(d + mapOf("open" to "KHEER", "servings" to "3"))
        assertEquals(listOf("1/2", "1/8", "1/4", "2", "1"), o.rows.map { it[0] })
        // For 4 (x 2/3): 2/3 litre, 1/6 cup = 0.17, 1/3 cup, 8/3 = 2 2/3 cardamoms, 4/3 = 1 1/3 tbsp.
        val f = s.compute(d + mapOf("open" to "kheer", "servings" to "4"))
        assertEquals(listOf("2/3", "0.17", "1/3", "2 2/3", "1 1/3"), f.rows.map { it[0] }); assertEquals("Kheer for 4 (written for 6, amounts × 0.67)", f.items[1].second)
        assertEquals("Kheer for 6 (as written)", s.compute(d + mapOf("open" to "kheer", "servings" to "6")).items[1].second)
    }

    @Test fun listAndFind() {
        val o = s.compute(d + mapOf("open" to "", "have" to "salt"))
        assertEquals(listOf(listOf("Aloo Paratha", "6", "6", "3"), listOf("Chicken Karahi", "4", "8", "4"), listOf("Kheer", "6", "5", "3")), o.rows)
        assertEquals("Recipes that use salt" to "Chicken Karahi, Aloo Paratha", o.items[2])
        assertEquals("Kheer", s.compute(d + ("have" to "Milk, sugar")).items[3].second)
        assertEquals("None", s.compute(d + ("have" to "beef")).items[3].second)
    }

    @Test fun numberedSteps() {
        // "1. Boil water" used to be read as an ingredient and refused as a bad amount.
        val r = parseRecipes("# Chai, serves 2\n2 cups water\n1 cup milk\n1. Boil the water with tea.\n2) Add milk and sugar.")[0]
        assertEquals(2, r.ingredients.size); assertEquals(listOf("Boil the water with tea.", "Add milk and sugar."), r.steps)
    }

    @Test fun pretty() {
        assertEquals("1 1/3", pretty(4.0 / 3)); assertEquals("0.6", pretty(0.6)); assertEquals("12", pretty(12.0)); assertEquals("2 1/2", pretty(2.5))
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { parseRecipes("1 kg chicken") }
        assertThrows(InputError::class.java) { parseRecipes("# Karahi\n1 kg chicken") }
        assertThrows(InputError::class.java) { parseRecipes("# Karahi, serves 4\n- Cook it.") }
        assertThrows(InputError::class.java) { parseRecipes("# Karahi, serves 4\n1/0 cup oil") }
        assertThrows(InputError::class.java) { parseRecipes("# Karahi, serves 4\n2-3 chillies") }
        assertThrows(InputError::class.java) { parseRecipes("# Karahi, serves 4\n1 kg chicken\n# karahi, serves 2\n1 kg mutton") }
        assertThrows(InputError::class.java) { parseRecipes("# Karahi, serves 0\n1 kg chicken") }
        val e = assertThrows(InputError::class.java) { s.compute(d + ("open" to "biryani")) }
        assertEquals("No recipe matches \"biryani\". Saved: Chicken Karahi, Kheer, Aloo Paratha.", e.message)
        assertThrows(InputError::class.java) { s.compute(d + ("servings" to "0")) }
    }
}
