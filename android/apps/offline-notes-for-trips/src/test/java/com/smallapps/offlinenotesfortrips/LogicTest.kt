package com.smallapps.offlinenotesfortrips

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + m) }

    @Test fun hunzaSheet() {
        // Costs 12,000 + 1,000 + 2,500 + 3,000 = 18,500, of which the boat ride (2,500) is done. Baltit Fort is the one sight left.
        val o = run()
        assertEquals("Notes for Hunza" to "7", o.items[0])
        assertEquals("1: Baltit Fort", o.items[1].second)
        assertEquals("1", o.items[2].second)
        assertEquals("Rs 18,500 (Rs 2,500 of it done)", o.items[3].second)
        assertEquals("Hotel manager Karim 0300-1234567", o.items[4].second)
        assertEquals("HUNZA\nStay:\n  - Eagle's Nest Hotel, Duikar, sunrise view (Rs 12,000)\nTransport:\n  - Jeep to Duikar from Karimabad (Rs 3,000)\n" +
            "See:\n  - Baltit Fort (Rs 1,000)\n  [x] Attabad Lake boat ride (Rs 2,500)\nFood:\n  - Walnut cake and apricot juice in Karimabad\n" +
            "Contact:\n  - Hotel manager Karim 0300-1234567\nTip:\n  - Fill the tank in Gilgit, few pumps further up", o.text)
        assertTrue("Attabad" !in run(mapOf("hideDone" to "true")).text!!)
    }

    @Test fun overview() {
        val o = run(mapOf("place" to ""))
        assertEquals("Destinations" to "3: Hunza, Skardu, Lahore", o.items[0])
        assertEquals("3: Baltit Fort, Deosai plains (open June to September), Upper Kachura lake", o.items[1].second)
        assertEquals("Rs 43,500 (Rs 2,500 of it done)", o.items[3].second)
        assertNull(o.text)
        assertEquals(listOf(listOf("Hunza", "7", "1", "1", "18,500"), listOf("Skardu", "3", "2", "0", "25,000"), listOf("Lahore", "2", "0", "1", "0")), o.rows)
    }

    @Test fun searchAndPrefix() {
        val s = run(mapOf("place" to "", "search" to "LAKE"))
        assertEquals(listOf("Attabad Lake boat ride", "Lake-side guest house", "Upper Kachura lake"), s.rows.map { it[2] })
        val k = run(mapOf("place" to "sk"))
        assertEquals("Notes for Skardu" to "3", k.items[0]); assertEquals("None noted", k.items[4].second)
        val n = parseNotes("Murree | buy | [ ] Shawl | 1,00,000\nMurree | Do | [X] Chair lift")
        assertEquals(100000.0, n[0].cost!!, 0.0); assertEquals("Buy", n[0].type); assertEquals("Shawl", n[0].text); assertTrue(n[1].done)
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { parseNotes("") }
        assertThrows(InputError::class.java) { parseNotes("Hunza | See") }
        assertThrows(InputError::class.java) { parseNotes("Hunza | See | Fort | 2,5") }
        assertThrows(InputError::class.java) { parseNotes("Hunza | See | Fort | free") }
        assertThrows(InputError::class.java) { parseNotes("Hunza | See | [x] ") }
        assertThrows(InputError::class.java) { run(mapOf("place" to "Swat")) }
        val e = assertThrows(InputError::class.java) { run(mapOf("notes" to "Hunza | See | A\nHyderabad | Food | B", "place" to "H")) }
        assertEquals("\"H\" could be Hunza, Hyderabad.", e.message)
    }
}
