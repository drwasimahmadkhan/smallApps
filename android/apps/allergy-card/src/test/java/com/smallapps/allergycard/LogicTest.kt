package com.smallapps.allergycard

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + m) }

    @Test fun summary() {
        val o = run()
        assertEquals("Peanuts (anaphylaxis)", o.items[0].second)
        assertEquals("3 (1 anaphylaxis, 1 severe, 1 mild)", o.items[1].second)
        assertEquals("Ammi, 0300-1234567", o.items[2].second)
        assertEquals("Penicillin: also avoid other penicillins such as amoxicillin, ampicillin and co-amoxiclav (Augmentin)", o.items[3].second)
        assertEquals(listOf("Peanuts", "anaphylaxis", "throat swelling"), o.rows[0])
        assertEquals(listOf("Dust", "mild", "sneezing"), o.rows[2])
    }

    @Test fun card() {
        val lines = run().text!!.lines()
        assertEquals("Name: Ayesha Khan", lines[1]); assertEquals("Blood group: B+", lines[2])
        assertEquals("! Peanuts - ANAPHYLAXIS: throat swelling", lines[5])
        assertEquals("  Dust - mild: sneezing", lines[7])
        assertTrue(lines.contains("Bilal (husband): +92 321 7654321"))
        assertEquals("Rescue 1122 / Edhi ambulance 115", lines.last())
    }

    @Test fun phonesAndPen() {
        assertEquals("042-35761234".replace("-", ""), parsePhone("042-35761234", "x")); assertEquals("1122", parsePhone("1122", "x"))
        assertEquals("+92 300 1234567", parsePhone("0092 300 1234567", "x"))
        val o = run(mapOf("pen" to "false", "allergies" to "Aspirin, moderate, wheezing\nBee sting, anaphylaxis"))
        assertEquals("Not carried: ask your doctor whether you should carry one", o.items[4].second)
        assertTrue(o.items[3].second.startsWith("Aspirin: ask before other anti-inflammatory painkillers"))
        assertEquals("No known allergies", run(mapOf("allergies" to "")).items[0].second)
    }

    @Test fun reactionsWithCommasAndPhoneForms() {
        // The reaction keeps its own commas; severities sort worst first; "Anaphylactic" counts as anaphylaxis.
        val a = parseAllergies("Pollen, moderate, sneezing, itchy eyes\nShellfish, Anaphylactic, swelling, low blood pressure")
        assertEquals(Allergy("Shellfish", 3, "swelling, low blood pressure"), a[0])
        assertEquals(Allergy("Pollen", 1, "sneezing, itchy eyes"), a[1])
        assertEquals("0321-7654321", parsePhone("0321 7654321", "x"))
        assertEquals("+92 4235761234", parsePhone("+92 42 35761234", "x")) // Lahore landline: area code 42, no 0 after +92
        assertEquals("+442079460000", parsePhone("+44 20 7946 0000", "x"))
        // A +92 mobile needs 10 digits after the code, and the leading 0 is dropped after +92.
        assertThrows(InputError::class.java) { parsePhone("+92 300 123456", "x") }
        assertThrows(InputError::class.java) { parsePhone("+92 0300 1234567", "x") }
    }

    @Test fun badInput() {
        assertThrows(InputError::class.java) { parseAllergies("Penicillin, very bad") }
        assertThrows(InputError::class.java) { parsePhone("0300-12345", "x") }
        assertThrows(InputError::class.java) { parsePhone("call me", "x") }
        assertThrows(InputError::class.java) { run(mapOf("contacts" to "")) }
        assertThrows(InputError::class.java) { run(mapOf("contacts" to "Ammi 03001234567")) }
        val e = assertThrows(InputError::class.java) { run(mapOf("name" to " ")) }
        assertEquals("Enter the name for the card.", e.message)
    }
}
