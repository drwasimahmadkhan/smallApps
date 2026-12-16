package com.smallapps.firstaidguideoffline

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val s = buildSpec()
    private fun run(m: Map<String, String> = emptyMap()) = s.compute(s.defaults() + m)

    // Checked against AHA / Resuscitation Council UK lay guidance: adult 5-6 cm, child about 5 cm, baby about 4 cm,
    // 100-120 a minute, 30 compressions to 2 breaths; choking babies get chest thrusts, never abdominal thrusts.
    @Test fun cprByAge() {
        val adult = run().text!!
        assertTrue(adult.contains("5 to 6 cm deep, 100 to 120 times a minute")); assertTrue(adult.startsWith("1. Check it is safe"))
        assertTrue(adult.contains("2. Call 1122 now"))
        val baby = run(mapOf("age" to AGES[2])).text!!
        assertTrue(baby.contains("two fingers just below the line between the nipples, about 4 cm deep"))
        assertTrue(run(mapOf("age" to AGES[1])).text!!.contains("about 5 cm deep"))
        assertEquals("Not breathing (CPR) (baby)", run(mapOf("age" to AGES[2])).items[0].second)
    }

    @Test fun chokingBabyVsAdult() {
        val baby = run(mapOf("topic" to "Choking", "age" to AGES[2])).text!!
        assertTrue(baby.contains("up to 5 chest thrusts")); assertTrue(baby.contains("Never give abdominal thrusts to a baby"))
        assertTrue(run(mapOf("topic" to "Choking")).text!!.contains("up to 5 abdominal thrusts"))
    }

    @Test fun searchAndNumber() {
        assertEquals(listOf("Snake bite"), search("snake").map { it.name })
        assertEquals(listOf("Nosebleed"), search("Nakseer").map { it.name })
        assertEquals(listOf("Burns and scalds"), search("burn").map { it.name }); assertEquals(listOf("Seizure (fit)"), search("mirgi fit").map { it.name })
        val o = run(mapOf("search" to "dog", "number" to "999"))
        assertEquals("Dog or animal bite", o.items[0].second)
        assertEquals("Wash the wound straight away with soap and plenty of running water for 15 minutes.", o.items[1].second)
        assertEquals("999 for an ambulance", o.items[2].second)
        assertTrue(run(mapOf("topic" to "Heatstroke")).text!!.contains("2. Call 1122 if they are confused"))
        assertEquals(16, TOPICS.size); assertEquals(16, run().rows.size)
    }

    @Test fun noMatchIsNotAnError() {
        val o = run(mapOf("search" to "zebra crossing"))
        assertTrue(o.items[0].second.startsWith("Nothing matches")); assertEquals(16, o.rows.size)
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { run(mapOf("number" to "")) }
        assertThrows(InputError::class.java) { run(mapOf("number" to "11 22 33 44")) }
        assertThrows(InputError::class.java) { run(mapOf("search" to "x".repeat(61))) }
        val e = assertThrows(InputError::class.java) { run(mapOf("number" to "call me")) }
        assertEquals("Enter the emergency number as 2 to 6 digits, like 1122.", e.message)
    }
}
