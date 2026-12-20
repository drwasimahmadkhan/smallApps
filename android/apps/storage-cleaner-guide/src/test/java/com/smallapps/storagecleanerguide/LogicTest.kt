package com.smallapps.storagecleanerguide

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val spec = buildSpec()
    private fun run(m: Map<String, String> = emptyMap()) = spec.compute(spec.defaults() + m)

    @Test fun defaults() {
        // Need 10 - 2.5 = 7.5 GB. Deletable: WhatsApp videos 6.2, camera 14 x 20% = 2.8, apps 1.8, WhatsApp images 1.05, downloads 0.85.
        // Biggest first: 6.2, then 1.3 of the camera's 2.8. Free after 10 GB = 15.6% of 64. Most possible 12.7 GB.
        val o = run()
        assertEquals("Delete WhatsApp videos (6.2 GB), then 1.3 GB of Photos and videos (camera)", o.items[0].second)
        assertEquals("7.5 GB", o.items[1].second)
        assertEquals("10 GB of 64 GB (15.6%)", o.items[2].second)
        assertEquals("12.7 GB", o.items[3].second)
        assertEquals("Apps, 18 GB (28.1% of the phone)", o.items[4].second)
        assertEquals(listOf("Apps", "18 GB", "28.1%", "1.8 GB", "Keep"), o.rows[0].take(5))
        assertEquals(listOf("WhatsApp videos", "6.2 GB", "9.7%", "6.2 GB", "Delete 6.2 GB"), o.rows[3].take(5))
        assertEquals(listOf("Downloads", "850 MB", "1.3%", "850 MB", "Keep"), o.rows[5].take(5))
    }

    @Test fun cannotReachTarget() {
        // Need 17.5 GB but only 12.7 GB can go: short by 4.8 GB; free after 15.2 GB = 23.75% -> 23.8%.
        val o = run(mapOf("target" to "20"))
        assertEquals("12.7 GB, short by 4.8 GB: move photos and videos to a computer, USB drive or cloud", o.items[3].second)
        assertEquals("15.2 GB of 64 GB (23.8%)", o.items[2].second)
        assertTrue(o.items[0].second.startsWith("Delete WhatsApp videos (6.2 GB), then 2.8 GB of Photos"))
    }

    @Test fun enoughAlreadyAndUnits() {
        val o = run(mapOf("free" to "12", "items" to "Games, 1.5 GB\nDownloads, 300 MB"))
        assertEquals("Nothing to delete: you already have 12 GB free", o.items[0].second)
        assertEquals("0", o.items[1].second)
        assertEquals(1.5, parseSize("1500 MB", "x"), 1e-9); assertEquals(1000.0, parseSize("1 TB", "x"), 1e-9)
        assertEquals(0.3, parseShare("30%", "x"), 1e-9); assertEquals(0.0, parseShare("keep", "x"), 1e-9)
        assertEquals("Uninstall games you no longer play", tip("Games"))
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { parseSize("6,2 GB", "x") }
        assertThrows(InputError::class.java) { parseSize("lots", "x") }
        assertThrows(InputError::class.java) { parseShare("150%", "x") }
        assertThrows(InputError::class.java) { run(mapOf("free" to "70")) }
        assertThrows(InputError::class.java) { run(mapOf("target" to "100")) }
        val e = assertThrows(InputError::class.java) { run(mapOf("items" to "Videos, 40 GB\nWhatsApp videos, 30 GB")) }
        assertTrue(e.message!!.contains("counted twice"))
        assertThrows(InputError::class.java) { run(mapOf("items" to "")) }
        assertThrows(InputError::class.java) { run(mapOf("total" to "0")) }
    }
}
