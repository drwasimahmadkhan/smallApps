package com.smallapps.emergencysos

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val d = buildSpec().defaults()
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().compute(d + m)
    private val three = "Ammi, 0300 1234567\nBhai, +92 321 7654321\nOffice, 042-35761234"

    @Test fun messageAndContactsByHand() {
        val o = run(mapOf("contacts" to three))
        // The default message with the preview point filled in is 141 plain characters: one SMS each, 3 in all.
        assertEquals("EMERGENCY: I need help. My location: https://maps.google.com/?q=31.52037,74.35875 " +
            "(accurate to about 12 m, at 10:30). Please call me or come.", o.text)
        assertEquals("3 (2 mobile)", o.items[0].second)
        assertEquals("1 part per contact (141 characters, GSM 7-bit)", o.items[1].second)
        assertEquals("3 (your normal SMS rates apply)", o.items[2].second)
        assertEquals(listOf("Bhai", "+923217654321", "Pakistani mobile"), o.rows[1])
        assertEquals("Landline? SMS may not arrive", o.rows[2][2])
        assertEquals("03001234567;+923217654321;04235761234", smsRecipients(parseContacts(three)))
    }

    @Test fun smsPartsFollowTheGsmRules() {
        // 160 plain characters fit one SMS; 161 need two parts of up to 153.
        assertEquals(Triple(160, 1, "GSM 7-bit"), smsParts("a".repeat(160)))
        assertEquals(2, smsParts("a".repeat(161)).second)
        assertEquals(3, smsParts("a".repeat(307)).second) // 153 + 153 + 1
        // The euro sign and brackets are in the extension table: two units each.
        assertEquals(7, smsParts("[5€]").first) // 2 + 1 + 2 + 2
        // Urdu goes as Unicode: 70 per single SMS, 67 per part.
        assertEquals(Triple(70, 1, "Unicode (UCS-2)"), smsParts("م".repeat(70)))
        assertEquals(2, smsParts("م".repeat(71)).second)
        assertEquals("05:00", clock(0, 300)); assertEquals("23:59", clock(-60_000, 0))
    }

    @Test fun messageWithoutAFixOrWithAnOldOne() {
        val t = "Help! {link} ±{accuracy} m at {time}"
        assertEquals("Help! (my phone could not find my location) ±? m at ?", fillTemplate(t, null))
        assertEquals("Help! https://maps.google.com/?q=24.86070,67.00110 ±35 m at 09:15 (older remembered location)",
            fillTemplate(t, Fix(24.8607, 67.0011, 35.4, "09:15", old = true)))
        assertEquals("Help! https://maps.google.com/?q=-33.86880,151.20930 ±? m at 21:40", fillTemplate(t, Fix(-33.8688, 151.2093, Double.NaN, "21:40")))
        assertEquals("Pakistani mobile", numberNote("00923001234567"))
        assertEquals("International", numberNote("+447700900123"))
        assertTrue(numberNote("0300123456").startsWith("Check"))
        assertEquals("None yet: add them above", run().items[0].second)
    }

    @Test fun badInputIsRefusedKindly() {
        val e = assertThrows(InputError::class.java) { run(mapOf("message" to "Help me please")) }
        assertEquals("Put {link} in the message, so your contacts get your location.", e.message)
        assertThrows(InputError::class.java) { run(mapOf("message" to "Help {lnk}")) }
        assertThrows(InputError::class.java) { run(mapOf("contacts" to "Ammi 0300 1234567")) }
        assertThrows(InputError::class.java) { run(mapOf("contacts" to "Ammi, 0300-12A4567")) }
        assertThrows(InputError::class.java) { run(mapOf("contacts" to "Ammi, 12345")) }
        assertThrows(InputError::class.java) { run(mapOf("contacts" to "Ammi, 03001234567\nAmmi 2, 0300 1234567")) }
        assertThrows(InputError::class.java) { run(mapOf("lat" to "95")) }
        assertThrows(InputError::class.java) { run(mapOf("message" to "{link} " + "x".repeat(600))) }
    }
}
