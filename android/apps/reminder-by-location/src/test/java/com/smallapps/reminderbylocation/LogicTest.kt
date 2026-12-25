package com.smallapps.reminderbylocation

import com.smallapps.common.InputError
import com.smallapps.common.PlaceAlerts
import com.smallapps.common.PlaceState
import com.smallapps.common.PlaceZone
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.LocalDate

class LogicTest {
    private val today = LocalDate.of(2026, 12, 20)
    private fun run(vararg changes: Pair<String, String>) = buildSpec(today).let { s -> s.compute(s.defaults() + changes) }

    @Test fun distanceAndBearingWorkedByHand() {
        // One degree of longitude on the equator is 2πR/360 = 6,371,008.8 × 0.0174533 = 111,195.1 m; due east is 90°.
        assertEquals(111_195.1, PlaceAlerts.distanceM(0.0, 0.0, 0.0, 1.0), 0.2)
        assertEquals(90.0, PlaceAlerts.bearingDeg(0.0, 0.0, 0.0, 1.0), 1e-9)
        assertEquals(180.0, PlaceAlerts.bearingDeg(1.0, 0.0, 0.0, 0.0), 1e-9)
        assertEquals(270.0, PlaceAlerts.bearingDeg(0.0, 1.0, 0.0, 0.0), 1e-9)
        // Half way round the Earth is πR = 3.14159265 × 6,371,008.8 = 20,015,114.4 m.
        assertEquals(20_015_114.4, PlaceAlerts.distanceM(0.0, 0.0, 0.0, 180.0), 1.0)
        // From 31.5210, 74.3600 to the office at 31.5204, 74.3587, by the flat-Earth formula (exact enough at this size):
        // north 0.0006° = 66.72 m, east 0.0013° × cos 31.5207° = 123.22 m, so 140.1 m at atan2(-123.22, -66.72) = 241.6° (SW).
        val v = viewFrom(parsePlaces(PLACE_EXAMPLE), 31.5210, 74.3600).single()
        assertEquals(140.1, v.distanceM, 0.2)
        assertEquals(241.6, v.bearingDeg, 0.2)
        assertEquals("SW", PlaceAlerts.compassPoint(v.bearingDeg))
        assertEquals(PlaceZone.INSIDE, v.zone)
    }

    @Test fun defaultFormShowsDistancesStatusAndArrivals() {
        val out = run()
        val items = out.items.toMap()
        assertEquals("Office: 140 m, inside", items["Nearest place"])
        assertEquals("Office", items["Places you are inside now"])
        // Two office visits and one pharmacy visit in the last 30 days.
        assertEquals("3 (Office 2, Pharmacy 1)", items["Arrivals in the last 30 days"])
        val office = out.rows[1]
        assertEquals(listOf("Office", "200 m", "140 m", "242° SW", "Inside", "2", "Sat 19 Dec 08:55"), office)
        // Home is 31.4697, 74.2728: well outside, so its distance to the edge is the distance less its 150 m radius.
        assertTrue(out.rows[0][4].startsWith("Outside, "))
        assertEquals(listOf("0", "never"), out.rows[0].subList(5, 7))
    }

    @Test fun edgeMarginAndMinimumGapStopRepeats() {
        // A 100 m place has a 50 m margin (25% would be 25 m, below the 50 m floor); a 1 km place has 250 m.
        assertEquals(50.0, PlaceAlerts.marginM(100.0), 0.0)
        assertEquals(250.0, PlaceAlerts.marginM(1000.0), 0.0)
        assertEquals(PlaceZone.INSIDE, PlaceAlerts.zone(100.0, 100.0))
        assertEquals(PlaceZone.EDGE, PlaceAlerts.zone(150.0, 100.0))
        assertEquals(PlaceZone.OUTSIDE, PlaceAlerts.zone(150.1, 100.0))
        val hour = 3_600_000L
        var s = PlaceAlerts.initial(PlaceZone.OUTSIDE)
        var r = PlaceAlerts.step(s, PlaceZone.INSIDE, 10 * hour, hour); s = r.first
        assertTrue("first arrival", r.second)
        r = PlaceAlerts.step(s, PlaceZone.EDGE, 10 * hour + 60_000, hour); s = r.first
        r = PlaceAlerts.step(s, PlaceZone.INSIDE, 10 * hour + 120_000, hour); s = r.first
        assertFalse("jitter at the edge is not a new arrival", r.second)
        r = PlaceAlerts.step(s, PlaceZone.OUTSIDE, 10 * hour + 20 * 60_000, hour); s = r.first
        r = PlaceAlerts.step(s, PlaceZone.INSIDE, 10 * hour + 30 * 60_000, hour); s = r.first
        assertFalse("back after 30 minutes, inside the 60 minute gap", r.second)
        r = PlaceAlerts.step(s, PlaceZone.OUTSIDE, 10 * hour + 50 * 60_000, hour); s = r.first
        r = PlaceAlerts.step(s, PlaceZone.INSIDE, 11 * hour + 5 * 60_000, hour)
        assertTrue("back after 65 minutes", r.second)
        assertEquals(PlaceState(false, 11 * hour + 5 * 60_000), r.first)
        // Already standing at a place when watching starts: no reminder until you have left it.
        assertFalse(PlaceAlerts.step(PlaceAlerts.initial(PlaceZone.INSIDE), PlaceZone.INSIDE, 0, hour).second)
    }

    @Test fun readsCoordinatesInSeveralForms() {
        assertEquals(31.5204 to 74.3587, parsePosition("31.5204, 74.3587", "your position"))
        assertEquals(31.5204 to 74.3587, parsePosition("31.5204 74.3587", "your position"))
        assertEquals(-33.8688 to 151.2093, parsePosition("33.8688 S, 151.2093 E", "your position"))
        assertEquals(1500.0, parseRadius("1.5 km", "the radius"), 0.0)
        assertEquals(200.0, parseRadius("200 m", "the radius"), 0.0)
        // Notes keep their commas; a name may be followed by a radius with a unit.
        val p = parsePlaces("Bank, 31.5, 74.3, 300 m, Deposit cheque, ask for slip").single()
        assertEquals("Deposit cheque, ask for slip", p.note)
        assertEquals("You have reached Bank: Deposit cheque, ask for slip", PlaceAlerts.message(p))
        assertEquals("Place 2, 31.52100, 74.36000, 150, ", newPlaceLine("Place 1, 1, 1, 100\nHome, 2, 2, 100", 31.521, 74.36))
    }

    @Test fun refusesBadInputWithFriendlyMessages() {
        fun msg(vararg c: Pair<String, String>) = assertThrows(InputError::class.java) { run(*c) }.message
        assertEquals("The latitude on line 1 must be at most 90.", msg("places" to "Home, 95, 74.3, 150"))
        assertEquals("The radius on line 1 must be at least 50 m: a phone's position is often 10 to 50 m off.", msg("places" to "Home, 31.5, 74.3, 20"))
        assertEquals("Line 2: \"home\" is listed twice. Give each place its own name.", msg("places" to "Home, 31.5, 74.3, 150\nhome, 31.6, 74.3, 150"))
        assertEquals("Enter the longitude on line 1 in decimal degrees, like 74.3587 (not \"east\").", msg("places" to "Home, 31.5, east, 150"))
        assertEquals("Line 1: 0, 0 is in the ocean off Africa. Check the latitude and longitude.", msg("places" to "Home, 0, 0, 150"))
        assertEquals("The latitude of your position: use N or S for a latitude and E or W for a longitude.", msg("here" to "31.5 E, 74.3 N"))
        assertEquals("Log line 1: the date is after today.", msg("log" to "2026-12-21 08:00, Office"))
        assertEquals("The minimum gap must be at least 5.", msg("gap" to "0"))
        assertTrue(msg("places" to "")!!.startsWith("Add at least one place"))
        // A blank position is fine: the table shows no distances.
        val out = run("here" to "")
        assertEquals("Type your position to see distances", out.items.toMap()["Nearest place"])
        assertEquals("—", out.rows[0][2])
    }
}
