package com.smallapps.qiblafinder

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.LocalDate

class LogicTest {
    private val s = buildSpec()
    private fun run(m: Map<String, String> = emptyMap()) = s.compute(s.defaults() + ("date" to "2026-12-16") + m)

    // Published Qibla bearings: New York 58.5 deg, London 119.0 deg, Jakarta 295.2 deg.
    @Test fun knownBearings() {
        assertEquals(58.48, qibla(40.7128, -74.0060), 0.02)
        assertEquals(118.99, qibla(51.5074, -0.1278), 0.02)
        assertEquals(295.15, qibla(-6.2088, 106.8456), 0.02)
        assertEquals(4794.0, distanceKm(51.5074, -0.1278), 2.0) // London to Makkah about 4,790 km
        assertEquals("2.3° south of west", describe(267.75)); assertEquals("31.5° north of east", describe(58.48)); assertEquals("due east", describe(90.0))
    }

    @Test fun lahoreWithDeclination() {
        // Lahore 31.550 N, 74.343 E: 260.3 deg, 9.7 deg south of west, about 3,598 km. With 3 deg east declination the compass reads 257.3.
        val o = run(mapOf("decl" to "3"))
        assertEquals("260.3° from true north (9.7° south of west)", o.items[0].second)
        assertEquals("257.3°", o.items[1].second); assertEquals("3,598 km", o.items[2].second)
    }

    // The sun is over the Kaaba about 27/28 May at 09:18 UTC and 15/16 July at 09:27 UTC; Pakistan is UTC+5.
    @Test fun sunOverTheKaaba() {
        val (may, ut) = sunOverKaaba(2026, 5)
        assertEquals(LocalDate.of(2026, 5, 28), may); assertEquals(9.3, ut, 1.5 / 60)
        assertEquals(LocalDate.of(2026, 7, 15), sunOverKaaba(2026, 7).first)
        assertEquals("28 May at 2:18 pm and 15 July at 2:27 pm your time: then every shadow in daylight points away from the Qibla", run().items[5].second)
    }

    // Separate NOAA-formula scan: London 21 June 2026 (UTC+1) sun at azimuth 119.0 at 10.48 h; at 299.0 at 20.30 h (7 deg high).
    // Karachi on 16 Dec: the sun sets south of west (about 245 deg), so it never reaches 267.7 deg in daylight.
    @Test fun sunMethod() {
        val face = sunInDirection(51.5074, -0.1278, 1.0, LocalDate.of(2026, 6, 21), qibla(51.5074, -0.1278))
        assertEquals(1, face.size); assertEquals(10.4817, face[0].first, 2.0 / 60)
        val back = sunInDirection(51.5074, -0.1278, 1.0, LocalDate.of(2026, 6, 21), (qibla(51.5074, -0.1278) + 180) % 360)
        assertEquals(20.3033, back[0].first, 2.0 / 60)
        val k = run(mapOf("city" to "Karachi"))
        assertEquals("Not on this date: the sun does not stand in the Qibla direction", k.items[3].second)
        assertEquals(14, k.rows.size)
        val lahoreJune = sunInDirection(31.550, 74.343, 5.0, LocalDate.of(2026, 6, 21), qibla(31.550, 74.343))
        assertEquals(14.0583, lahoreJune[0].first, 2.0 / 60)
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { run(mapOf("city" to OTHER, "coords" to "abc, 1")) }
        assertThrows(InputError::class.java) { run(mapOf("city" to OTHER, "coords" to "95, 10")) }
        assertThrows(InputError::class.java) { run(mapOf("decl" to "45")) }
        assertThrows(InputError::class.java) { run(mapOf("decl" to "2,5")) } // not silently read as 25
        assertThrows(InputError::class.java) { qibla(KAABA_LAT, KAABA_LNG) }
        val e = assertThrows(InputError::class.java) { run(mapOf("city" to OTHER, "coords" to "40.71, -74.0", "tz" to "5")) }
        assertTrue(e.message!!.contains("Check the time zone"))
    }
}
