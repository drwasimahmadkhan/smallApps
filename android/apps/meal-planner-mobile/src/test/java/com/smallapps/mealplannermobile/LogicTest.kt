package com.smallapps.mealplannermobile

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test

class LogicTest {
    private val s = buildSpec()
    private val d = s.defaults() + ("start" to "2026-12-14")

    @Test fun week() {
        // 13 meals planned; daal chawal x3 (250 g daal, 500 g rice, 1 onion each), chicken pulao x2 (750 g chicken, 1 kg rice, 2 onions),
        // paratha & omelette x2 (4 eggs, 500 g atta), karahi, aloo gosht and bhindi once.
        // Rice 3 x 500 g + 2 x 1 kg = 3.5 kg. Chicken 1 kg + 2 x 750 g = 2.5 kg. Onions 3 + 2 + 4 + 1 = 10. Atta 2 x 500 g + 500 g = 1.5 kg. Eggs 8.
        val o = s.compute(d)
        assertEquals("14 Dec to 20 Dec 2026", o.items[0].second); assertEquals("13 of 21", o.items[1].second)
        assertEquals("8: Wed breakfast, Thu breakfast, Thu lunch, Fri breakfast, Sat breakfast, Sat lunch, Sun lunch, Sun dinner", o.items[2].second)
        assertEquals("Daal chawal (3 times)", o.items[3].second)
        assertEquals("Leftover karahi, Haleem, Halwa puri", o.items[4].second)
        assertEquals(listOf("Mon 14 Dec", "Paratha & omelette", "Daal chawal", "Chicken karahi"), o.rows[0])
        assertEquals(listOf("Sun 20 Dec", "Halwa puri", "—", "—"), o.rows[6])
        val expected = "Shopping list for the week\n• atta: 1.5 kg\n• bhindi: 500 g\n• chicken: 2.5 kg\n• egg: 8\n• masoor daal: 750 g\n• mutton: 750 g\n" +
            "• oil: 0.5 cup\n• onion: 10\n• potato: 4\n• rice: 3.5 kg\n• tomato: 4"
        assertEquals(expected, o.text)
    }

    @Test fun weekStartingMidweek() {
        val o = s.compute(d + ("start" to "2026-12-16"))
        assertEquals(listOf("Wed 16 Dec", "—", "Daal chawal", "Bhindi & roti"), o.rows[0])
        assertEquals(listOf("Mon 21 Dec", "Paratha & omelette", "Daal chawal", "Chicken karahi"), o.rows[5])
        assertEquals("16 Dec to 22 Dec 2026", o.items[0].second)
    }

    @Test fun units() {
        // 600 g + 0.5 kg = 1.1 kg; 250 ml + 1 litre = 1.25 litre; 2 cup + 3 tbsp stay apart.
        val l = shopping(listOf(Need("rice", 600.0, "g"), Need("rice", 0.5, "kg"), Need("milk", 250.0, "ml"), Need("milk", 1.0, "litre"),
            Need("ghee", 2.0, "cup"), Need("ghee", 3.0, "tbsp")))
        assertEquals(listOf("ghee" to "2 cup", "ghee" to "3 tbsp", "milk" to "1.25 litre", "rice" to "1.1 kg"), l)
        // "kgs" and "gms" are common spellings and must add up with kg and g, not make a second line.
        assertEquals(listOf("daal" to "1.25 kg"), shopping(listOf(Need("daal", 1.0, "kgs"), Need("daal", 250.0, "gms"))))
    }

    @Test fun emptyWeek() {
        val o = s.compute(d + mapOf("plan" to "", "repeat" to "1"))
        assertEquals("0 of 21", o.items[1].second); assertEquals("None", o.items[3].second)
        assertEquals("Shopping list for the week\nNothing yet: add what each dish needs.", o.text)
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { parsePlan("Mon, Lunch") }
        assertThrows(InputError::class.java) { parsePlan("Funday, Lunch, Daal") }
        assertThrows(InputError::class.java) { parsePlan("Mon, Brunch, Daal") }
        val e = assertThrows(InputError::class.java) { parsePlan("Mon, Lunch, Daal\nmonday, lunch, Biryani") }
        assertEquals("Mon lunch is planned twice: Daal and Biryani.", e.message)
        assertThrows(InputError::class.java) { parseDishes("Daal chawal - daal 250 g") }
        assertThrows(InputError::class.java) { parseDishes("Daal chawal: daal some") }
        assertThrows(InputError::class.java) { parseDishes("Daal chawal: daal 0 g") }
        assertThrows(InputError::class.java) { s.compute(d + ("start" to "14-12-2026")) }
    }
}
