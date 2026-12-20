package com.smallapps.traveldocumentsvault

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("today" to "2026-12-16") + m) }

    @Test fun umrahTrip() {
        // Return 24 Jan 2027 + 6 months = 24 Jul 2027: Ali's passport (10 May 2027) is too short. Sana's visa ends 20 Jan, before return.
        // 16 Dec 2026 to 10 Jan 2027 = 15 + 10 = 25 days; the trip 10-24 Jan is 15 days.
        val o = run()
        assertEquals("2: passport of Ali Raza, visa of Sana Ali", o.items[0].second)
        assertEquals("2027-01-10 to 2027-01-24 (15 days), starts in 25 days", o.items[1].second)
        assertEquals("2027-07-24 (6 months after you return)", o.items[2].second)
        assertEquals("PK-757 LHE-JED, PNR ••••LM on 2027-01-10 (in 25 days)", o.items[3].second)
        assertEquals("8 for 2 people", o.items[4].second)
        assertEquals(listOf("Visa", "Sana Ali", "Umrah visa ••••4321", "2027-01-20", "Ends before you return (2027-01-24)", ""), o.rows[0])
        assertEquals(listOf("Passport", "Ali Raza", "•••••4567", "2027-05-10", "Renew: should be valid until 2027-07-24", ""), o.rows[1])
        assertEquals("Travel in 39 days", o.rows[3][4])
        assertEquals("AB1234567", run(mapOf("full" to "true")).rows[1][2])
    }

    @Test fun masking() {
        assertEquals("•••••-••••567-1", mask("35202-1234567-1"))
        assertEquals("Policy ••-•••81", mask("Policy TI-99881"))
        assertEquals("PK-757 LHE-JED", mask("PK-757 LHE-JED"))
        assertEquals("ABCDEFGH", mask("ABCDEFGH"))
    }

    @Test fun noTripAndOddCases() {
        // Without a trip, a passport should last 6 months from today (16 Jun 2027); other papers warn within 90 days.
        val o = run(mapOf("from" to "", "to" to ""))
        assertEquals("4: passport of Ali Raza, visa of Ali Raza, visa of Sana Ali, insurance of Ali Raza", o.items[0].second)
        assertEquals("No trip dates", o.items[1].second); assertEquals("2027-06-16 (6 months after today)", o.items[2].second)
        val x = run(mapOf("docs" to "Passport | X | P1 | 2026-12-01\nTicket | X | PK-300 | 2027-02-01\nFlight | X | PK-1 | 2026-12-10"))
        assertEquals("Expired 15 days ago", x.rows[0][4])
        assertEquals("Travel in 47 days (not on your trip dates)", x.rows.first { it[2] == "PK-300" }[4])
        assertEquals("Travelled 2026-12-10", x.rows.first { it[2] == "PK-1" }[4])
        assertEquals("PK-300 on 2027-02-01 (in 47 days)", x.items[3].second)
        assertEquals(Kind.ID, kindOf("NICOP")); assertEquals(Kind.LICENCE, kindOf("Driving license")); assertEquals(Kind.OTHER, kindOf("Hotel booking"))
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { parseDocs("") }
        assertThrows(InputError::class.java) { parseDocs("Passport | Ali | AB1234567") }
        assertThrows(InputError::class.java) { parseDocs("Passport | Ali | AB1234567 | 2031-02-30") }
        assertThrows(InputError::class.java) { parseDocs(" | Ali | AB1234567 | 2031-02-10") }
        assertThrows(InputError::class.java) { run(mapOf("months" to "30")) }
        assertThrows(InputError::class.java) { run(mapOf("months" to "six")) }
        assertThrows(InputError::class.java) { run(mapOf("to" to "")) }
        val e = assertThrows(InputError::class.java) { run(mapOf("to" to "2027-01-01")) }
        assertEquals("The return date is before the trip starts.", e.message)
    }
}
