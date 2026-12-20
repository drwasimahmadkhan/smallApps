package com.smallapps.islamicinheritancemobile

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val s = buildSpec()
    private fun run(m: Map<String, String> = emptyMap()) = s.compute(s.defaults() + m)
    private fun shares(r: Result) = r.shares.associate { it.heir to it.total.toString() }

    // Wife 1/8, father 1/6, mother 1/6 (there are children); residue 1 - 3/24 - 8/24 = 13/24 to 1 son and 1 daughter, 2 : 1,
    // so son 13/36 and daughter 13/72. On Rs 2,400,000: 300,000 / 400,000 / 400,000 / 866,667 / 433,333.
    @Test fun defaults() {
        val o = run()
        assertEquals(listOf("Wife", "1", "1/8", "12.50%", "Rs 300,000", "—", "1/8"), o.rows[0])
        assertEquals(listOf("Mother", "1/6", "Rs 400,000"), listOf(o.rows[1][0], o.rows[1][2], o.rows[1][4]))
        assertEquals(listOf("Son", "13/36", "Rs 866,667"), listOf(o.rows[3][0], o.rows[3][2], o.rows[3][4]))
        assertEquals(listOf("Daughter", "13/72", "Rs 433,333"), listOf(o.rows[4][0], o.rows[4][2], o.rows[4][4]))
        assertEquals("Rs 2,400,000", o.items[0].second)
    }

    @Test fun awlHusbandMotherTwoSisters() {
        // Husband 1/2 + two sisters 2/3 + mother 1/6 = 8/6: reduced to 3/8, 4/8, 1/8 (the classic 'awl from 6 to 8).
        val r = distribute(Heirs(husband = true, mother = true, sisters = 2))
        assertEquals(mapOf("Husband" to "3/8", "Mother" to "1/8", "Full sisters" to "1/2"), shares(r))
        assertEquals("1/4", r.shares.first { it.heir == "Full sisters" }.each.toString())
    }

    @Test fun umariyyahAndRadd() {
        // Wife, father, mother: wife 1/4, mother 1/3 of 3/4 = 1/4, father the residue 1/2.
        assertEquals(mapOf("Wife" to "1/4", "Mother" to "1/4", "Father" to "1/2"), shares(distribute(Heirs(wives = 1, father = true, mother = true))))
        // Husband, father, mother: husband 1/2, mother 1/6, father 1/3.
        assertEquals(mapOf("Husband" to "1/2", "Mother" to "1/6", "Father" to "1/3"), shares(distribute(Heirs(husband = true, father = true, mother = true))))
        // Mother 1/6 and one daughter 1/2 leave 1/3, returned 1 : 3, so 1/4 and 3/4.
        assertEquals(mapOf("Mother" to "1/4", "Daughter" to "3/4"), shares(distribute(Heirs(mother = true, daughters = 1))))
        // Husband 1/4 and a daughter 1/2: the spouse gets no radd, so the daughter takes 3/4.
        assertEquals(mapOf("Husband" to "1/4", "Daughter" to "3/4"), shares(distribute(Heirs(husband = true, daughters = 1))))
    }

    @Test fun blockingAndResidue() {
        // A daughter with a full sister: 1/2 each (the sister takes the residue with daughters).
        assertEquals(mapOf("Daughter" to "1/2", "Full sister" to "1/2"), shares(distribute(Heirs(daughters = 1, sisters = 1))))
        // Father with two daughters: daughters 2/3, father 1/6 plus residue 1/6 = 1/3; brothers are blocked by the father.
        assertEquals(mapOf("Daughters" to "2/3", "Father" to "1/3"), shares(distribute(Heirs(daughters = 2, father = true, brothers = 3))))
        // Wife, 2 brothers, 1 sister, no children or parents: wife 1/4, residue 3/4 shared 2:2:1, so sister 3/20 and brothers 3/5 (3/10 each).
        val r = distribute(Heirs(wives = 1, brothers = 2, sisters = 1))
        assertEquals(mapOf("Wife" to "1/4", "Full brothers" to "3/5", "Full sister" to "3/20"), shares(r))
        // Maternal half-siblings: two take 1/3 together; with the mother (1/6 because of two siblings) radd makes it 2/3 and 1/3.
        assertEquals(mapOf("Mother" to "1/3", "Maternal half-siblings" to "2/3"), shares(distribute(Heirs(mother = true, maternal = 2))))
    }

    @Test fun onlyWifeAndBequestCap() {
        val o = run(mapOf("sons" to "0", "daughters" to "0", "father" to "false", "mother" to "false", "estate" to "1200000", "debts" to "300000", "bequest" to "500000"))
        // 1,200,000 - 300,000 = 900,000; bequest capped at 300,000; 600,000 left; wife 1/4 = 150,000; 3/4 not settled.
        assertEquals("Rs 600,000", o.items[0].second)
        assertTrue(o.items[1].second.contains("Rs 300,000 bequest (capped"))
        assertEquals("Rs 150,000", o.rows[0][4]); assertTrue(o.items[3].second.startsWith("3/4 (Rs 450,000)"))
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { distribute(Heirs(husband = true, wives = 1)) }
        assertThrows(InputError::class.java) { distribute(Heirs()) }
        assertThrows(InputError::class.java) { run(mapOf("wives" to "5")) }
        assertThrows(InputError::class.java) { run(mapOf("sons" to "1.5")) }
        assertThrows(InputError::class.java) { run(mapOf("estate" to "lots")) }
        assertThrows(InputError::class.java) { run(mapOf("estate" to "1,5")) } // not silently read as 15
        assertEquals("Rs 2,400,000", run(mapOf("estate" to "24,00,000")).items[0].second) // lakh grouping is fine
        val e = assertThrows(InputError::class.java) { run(mapOf("debts" to "3000000")) }
        assertEquals("Debts and costs take the whole estate, so nothing is left to inherit.", e.message)
    }
}
