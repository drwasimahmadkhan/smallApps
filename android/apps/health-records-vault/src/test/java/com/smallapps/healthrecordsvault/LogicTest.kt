package com.smallapps.healthrecordsvault

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.LocalDate

class LogicTest {
    private val spec = buildSpec()
    private val today = LocalDate.parse("2026-12-16")
    private fun run(m: Map<String, String> = emptyMap()) = spec.compute(spec.defaults() + ("today" to "2026-12-16") + m)

    @Test fun defaults() {
        // HbA1c 6.8 is above 4.0-5.6 (High) and up 0.4 from 6.4; Vitamin D 18 is below 30-100 (Low).
        // Vitamin D was last done 1 Jun 2025: 18 whole months before 16 Dec 2026. 10 Dec 2026 is a Thursday.
        val o = run()
        assertEquals("HbA1c 6.8 % (High); Vitamin D 18 ng/mL (Low)", o.items[0].second)
        assertEquals("7 records of 6 tests, 4 report days", o.items[1].second)
        assertEquals("Thursday, 10 December 2026: Hepatitis C antibody, Chest X-ray", o.items[2].second)
        assertEquals("Vitamin D (last 2025-06-01, 18 months ago)", o.items[3].second)
        assertEquals(listOf("2026-12-10", "Hepatitis C antibody", "Negative", "Negative", "Normal", "first", "Excel Labs"), o.rows[0])
        assertEquals(listOf("2026-12-10", "Chest X-ray", "Normal", "—", "—", "first", "Dr. Saima: lungs clear"), o.rows[1])
        assertEquals(listOf("2026-11-02", "HbA1c", "6.8 %", "4.0-5.6", "High", "+0.4", "Chughtai Lab"), o.rows[2])
        assertEquals(listOf("2026-11-02", "Platelets", "250,000 /uL", "150000-450000", "Normal", "first", "Chughtai Lab"), o.rows[4])
    }

    @Test fun rangesAndEdges() {
        val r = parseRecords("2026-12-01, LDL, 100, mg/dL, <100\n2026-12-01, HDL, 40, mg/dL, >=40\n2026-12-01, TSH, 0.3, mIU/L, 0.4 to 4.0\n2026-12-01, Urine sugar, Trace, , Nil", today)
        assertEquals(listOf("High", "Normal", "Low", "Differs"), r.map { flag(it) })
        // A range end equal to the value is still normal when inclusive.
        assertEquals("Normal", flag(parseRecords("2026-12-01, HbA1c, 5.6, %, 4.0-5.6", today)[0]))
    }

    @Test fun searchAndChange() {
        val o = run(mapOf("search" to "hba1c"))
        assertEquals(2, o.rows.size); assertEquals("first", o.rows[1][5]); assertEquals("2 records matching \"hba1c\"", o.items[4].second)
        val w = spec.compute(mapOf("records" to "2026-01-01, Dengue NS1, Positive\n2026-01-05, dengue ns1, Negative", "search" to "", "today" to "2026-12-16", "stale" to "6"))
        assertEquals("was Positive", w.rows[0][5]); assertEquals("dengue ns1 (last 2026-01-05, 11 months ago)", w.items[3].second)
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { parseRecords("", today) }
        // "1,5" must not quietly become 15.
        val e = assertThrows(InputError::class.java) { parseRecords("2026-12-01, Hb, 1,5, g/dL", today) }
        assertTrue(e.message!!.contains("with a dot"))
        assertThrows(InputError::class.java) { parseRecords("2026-12-01, Hb, 12x, g/dL", today) }
        assertThrows(InputError::class.java) { parseRecords("2026-12-20, Hb, 12, g/dL", today) }
        assertThrows(InputError::class.java) { parseRecords("2026-12-01, Hb, 12, g/dL, 17-13", today) }
        assertThrows(InputError::class.java) { parseRecords("2026-12-01, Hb, Positive, , 12-17", today) }
        assertThrows(InputError::class.java) { run(mapOf("search" to "zzz")) }
        assertThrows(InputError::class.java) { run(mapOf("stale" to "abc")) }
    }
}
