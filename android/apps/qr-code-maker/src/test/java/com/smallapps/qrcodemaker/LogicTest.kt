package com.smallapps.qrcodemaker

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + m) }

    @Test fun defaultLink() {
        // "https://www.pbs.gov.pk" is 22 bytes; 1-M holds 14, 2-M holds 26 -> version 2, 25 x 25, 22/26 = 85%.
        val o = run()
        assertEquals("Version 2, 25 × 25 squares", o.items[0].second)
        assertEquals("22 of 26 bytes (85%)", o.items[1].second)
        assertEquals("about 15%", o.items[2].second)
        assertEquals("https://www.pbs.gov.pk", o.text)
    }

    @Test fun phoneSmsEmailAndContactPayloads() {
        assertEquals("tel:03001234567", payload("Phone number", "0300-123 4567", ""))
        assertEquals("tel:+923001234567", payload("Phone number", "+92 (300) 1234567", ""))
        assertEquals("SMSTO:03001234567:Main pohanch gaya", payload("SMS message", "0300 1234567", "Main pohanch gaya"))
        assertEquals("mailto:ali@example.com?subject=Fee%20receipt", payload("Email", "ali@example.com", "Fee receipt"))
        assertEquals("BEGIN:VCARD\nVERSION:3.0\nN:Khan\\, Sara;;;;\nFN:Khan\\, Sara\nTEL:03001234567\nEND:VCARD",
            payload("Contact card", "0300 1234567", "Khan, Sara"))
    }

    @Test fun levelChangesSize() {
        // 18 bytes ("tel:+923001234567" is 17; "SMSTO:..." longer). "tel:03001234567" = 15 bytes:
        // 1-L holds 17 -> version 1; 1-H holds 7, 2-H 14, 3-H 24 -> version 3 (29 x 29).
        val low = run(mapOf("kind" to "Phone number", "main" to "03001234567", "level" to LEVELS[0]))
        assertEquals("Version 1, 21 × 21 squares", low.items[0].second)
        val high = run(mapOf("kind" to "Phone number", "main" to "03001234567", "level" to LEVELS[3]))
        assertEquals("Version 3, 29 × 29 squares", high.items[0].second)
        assertEquals("15 of 24 bytes (63%)", high.items[1].second)
        val www = run(mapOf("main" to "www.example.com"))
        assertTrue(www.note.contains("https://"))
    }

    @Test fun urduTextCountsUtf8Bytes() {
        // "سلام" is 4 Arabic-script letters, 2 bytes each in UTF-8 = 8 bytes.
        val o = run(mapOf("main" to "سلام", "level" to LEVELS[0]))
        assertEquals("8 of 17 bytes (47%)", o.items[1].second)
    }

    @Test fun badInputIsRefused() {
        val empty = assertThrows(InputError::class.java) { run(mapOf("main" to "   ")) }
        assertTrue(empty.message!!.contains("Type the text"))
        assertThrows(InputError::class.java) { payload("Phone number", "0300-CALL-ME", "") }
        assertThrows(InputError::class.java) { payload("Phone number", "12345", "") }
        assertThrows(InputError::class.java) { payload("Email", "ali at example", "") }
        assertThrows(InputError::class.java) { payload("Contact card", "03001234567", "") }
        val long = assertThrows(InputError::class.java) { run(mapOf("main" to "x".repeat(1274), "level" to LEVELS[3])) }
        assertTrue(long.message!!.contains("1274 bytes") && long.message!!.contains("1273"))
        assertEquals(1273, makeCode(buildSpec().defaults() + mapOf("main" to "x".repeat(1273), "level" to LEVELS[3])).second.let { Qr.maxBytes(it.version, it.ecc) })
    }
}
