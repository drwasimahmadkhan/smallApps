package com.smallapps.deviceinfo

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + m) }

    @Test fun whatFits() {
        // 23.5 GB free - 5 kept = 18.5 GB = 18,500 MB: 18,500 / 3 = 6,166 photos; 18,500 / 130 = 142.3 min = 2 h 22 min.
        // Used: 128 - 23.5 = 104.5 GB = 81.6% -> 82%.
        val o = run()
        assertEquals("6,166 photos", o.items[0].second)
        assertEquals("2 h 22 min", o.items[1].second)
        assertEquals("18.5 GB (after keeping 5 GB free)", o.items[2].second)
        assertEquals("82% (104.5 of 128 GB)", o.items[3].second)
        assertEquals("OK", o.items[4].second)
    }

    @Test fun nearlyFull() {
        val low = run(mapOf("total" to "64", "free" to "4"))
        assertEquals("0 photos", low.items[0].second); assertEquals("0 min", low.items[1].second)
        assertTrue(low.items[4].second.startsWith("Below your 5 GB reserve"))
        // 6 of 64 GB free = 9.4%: under 10%. 4,000 MB / 3 = 1,333 photos.
        val tight = run(mapOf("total" to "64", "free" to "6", "keep" to "2"))
        assertEquals("Under 10% free: getting full", tight.items[4].second)
        assertEquals("1,333 photos", tight.items[0].second)
        // Nothing free, nothing kept: full, not "below your 0 GB reserve". 64 - 0 = 64.0 GB used = 100%.
        val full = run(mapOf("total" to "64", "free" to "0", "keep" to "0"))
        assertEquals("Full: free up space before saving anything", full.items[4].second)
        assertEquals("100% (64.0 of 64 GB)", full.items[3].second)
        assertEquals("0 photos", full.items[0].second)
    }

    @Test fun phoneFacts() {
        assertEquals("Android 14 (API 34)", androidName(34)); assertEquals("Android 8.0 Oreo (API 26)", androidName(26))
        assertEquals("Newer than Android 16 (API 40)", androidName(40))
        assertEquals("118.0 GB", size(118_000_000_000L)); assertEquals("1.50 TB", size(1_500_000_000_000L)); assertEquals("734 MB", size(734_000_000L))
        // 1080 x 2400 px at 400 dpi: 2.7 x 6 in -> sqrt(7.29 + 36) = 6.58 in.
        assertEquals(6.58, diagonalInches(1080, 2400, 400.0, 400.0)!!, 0.005)
        assertNull(diagonalInches(1080, 2400, 0.0, 400.0))
        assertEquals(25.0, usedPercent(100, 75)!!, 1e-9); assertNull(usedPercent(100, 120))
        assertEquals("45 min", hoursMinutes(45.9)); assertEquals("1 h 0 min", hoursMinutes(60.0))
    }

    @Test fun badInputIsRefused() {
        val e = assertThrows(InputError::class.java) { run(mapOf("free" to "200")) }
        assertTrue(e.message!!.contains("cannot be more"))
        assertThrows(InputError::class.java) { run(mapOf("total" to "0")) }
        assertThrows(InputError::class.java) { run(mapOf("photo" to "0")) }
        assertThrows(InputError::class.java) { run(mapOf("video" to "lots")) }
        assertThrows(InputError::class.java) { run(mapOf("keep" to "-1")) }
    }
}
