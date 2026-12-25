package com.smallapps.donotdisturbscheduler

import com.smallapps.common.InputError
import com.smallapps.common.QuietHours
import com.smallapps.common.QuietHours.FILTER_ALARMS
import com.smallapps.common.QuietHours.FILTER_ALL
import com.smallapps.common.QuietHours.FILTER_NONE
import com.smallapps.common.QuietHours.FILTER_PRIORITY
import com.smallapps.common.QuietState
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.LocalDate
import java.time.LocalDateTime
import java.time.LocalTime

class LogicTest {
    // 2026-12-20 is a Sunday (1 Dec 2026 is a Tuesday), so 25 Dec 2026 is a Friday.
    private val today = LocalDate.of(2026, 12, 20)
    private fun at(s: String) = LocalDateTime.parse(s)
    private val rules = parseRules("Night: every day, 23:00, 07:00, priority only\nWork: Mon-Fri, 09:00, 17:00, alarms only\nJummah: Fri, 13:00, 14:30, total silence")
    private fun run(time: String, vararg changes: Pair<String, String>) =
        buildSpec(today, LocalTime.parse(time)).let { s -> s.compute(s.defaults() + changes) }

    @Test fun pastMidnightAndOverlapsWorkedByHand() {
        // The night rule that starts Sunday 23:00 still holds at 01:00 on Monday and ends at 07:00.
        assertEquals(QuietHours.PRIORITY, QuietHours.levelAt(rules, at("2026-12-21T01:00")))
        assertEquals(0, QuietHours.levelAt(rules, at("2026-12-21T07:00")))
        // A Friday-only rule past midnight belongs to Friday: it holds early Saturday, not early Friday.
        val late = parseRules("Fri, 22:00, 02:00, total")
        assertEquals(QuietHours.TOTAL, QuietHours.levelAt(late, at("2026-12-26T01:59")))
        assertEquals(0, QuietHours.levelAt(late, at("2026-12-25T01:00")))
        // Friday 13:30: work (alarms only) and Jummah (total silence) overlap, and the stricter one wins.
        assertEquals(QuietHours.TOTAL, QuietHours.levelAt(rules, at("2026-12-25T13:30")))
        assertEquals(at("2026-12-25T14:30") to QuietHours.ALARMS, QuietHours.nextChange(rules, at("2026-12-25T13:30")))
        assertEquals(at("2026-12-25T17:00"), QuietHours.quietUntil(rules, at("2026-12-25T13:30")))
        assertEquals(listOf("Work and Jummah, Fri 13:00 to 14:30: Total silence wins"), overlaps(rules, today))
    }

    @Test fun nextChangeAndWeekTotals() {
        val out = run("23:30")
        val items = out.items.toMap()
        assertEquals("Priority only until Mon 07:00 (Night)", items["Right now"])
        assertEquals("tomorrow 07:00: quiet hours end", items["Next change"])
        // Sun 20 to Sat 26 Dec: night 7 h (from Saturday's rule) + 6 × 8 h + 1 h (Saturday 23:00 to midnight) = 56 h;
        // work 5 × 8 h = 40 h less the 1 h 30 min of Jummah = 38 h 30 min; Jummah 1 h 30 min; total 96 h.
        assertEquals("96 h (Total silence 1 h 30 min, Alarms only 38 h 30 min, Priority only 56 h)", items["Quiet time in the next 7 days"])
        assertEquals(listOf("Sun 20 Dec", "00:00", "07:00", "Priority only", "Night"), out.rows[0])
        assertEquals(listOf("Sun 20 Dec", "23:00", "Mon 07:00", "Priority only", "Night"), out.rows[1])
        // Friday: work until Jummah, Jummah, then work again.
        val fri = out.rows.filter { it[0] == "Fri 25 Dec" }.map { it.subList(1, 4) }
        assertEquals(listOf(listOf("09:00", "13:00", "Alarms only"), listOf("13:00", "14:30", "Total silence"),
            listOf("14:30", "17:00", "Alarms only"), listOf("23:00", "Sat 07:00", "Priority only")), fri)
        assertEquals("Not quiet", run("08:00").items.toMap()["Right now"])
        assertEquals("today 23:00: Priority only", run("08:00").items.toMap()["Next change"])
    }

    @Test fun switchesAndPutsBackTheModeItFound() {
        val end = at("2026-12-21T07:00")
        var s = QuietState()
        // 23:00: the phone was in normal mode; Priority only is set and normal mode remembered.
        var step = QuietHours.step(QuietHours.PRIORITY, FILTER_ALL, s, at("2026-12-20T23:00"), end)
        assertEquals(FILTER_PRIORITY, step.set); s = step.state
        // A stricter rule starts on top: the mode follows it, then goes back to Priority only.
        step = QuietHours.step(QuietHours.TOTAL, FILTER_PRIORITY, s, at("2026-12-21T01:00"), end)
        assertEquals(FILTER_NONE, step.set); s = step.state
        step = QuietHours.step(QuietHours.PRIORITY, FILTER_NONE, s, at("2026-12-21T02:00"), end)
        assertEquals(FILTER_PRIORITY, step.set); s = step.state
        // 07:00: quiet hours over, normal mode is put back and nothing is held any more.
        step = QuietHours.step(0, FILTER_PRIORITY, s, end, null)
        assertEquals(FILTER_ALL, step.set)
        assertEquals(QuietState(), step.state)
        // The user had Priority only on already and the rule is Alarms only: Alarms only, then Priority only again at the end.
        step = QuietHours.step(QuietHours.ALARMS, FILTER_PRIORITY, QuietState(), at("2026-12-21T09:00"), at("2026-12-21T17:00"))
        assertEquals(FILTER_ALARMS, step.set)
        assertEquals(FILTER_PRIORITY, QuietHours.step(0, FILTER_ALARMS, step.state, at("2026-12-21T17:00"), null).set)
        // Already quieter than the rule (total silence set by the user): left alone, and not touched at the end either.
        step = QuietHours.step(QuietHours.PRIORITY, FILTER_NONE, QuietState(), at("2026-12-20T23:00"), end)
        assertNull(step.set)
        assertNull(QuietHours.step(0, FILTER_NONE, step.state, end, null).set)
    }

    @Test fun endNowAndUserChangesAreRespected() {
        val end = at("2026-12-21T07:00")
        val holding = QuietState(found = FILTER_ALL, ours = FILTER_PRIORITY)
        // "End quiet hours now" at 01:00: normal mode is back, and the schedule waits until 07:00.
        val ended = QuietHours.endNow(QuietHours.PRIORITY, FILTER_PRIORITY, holding, at("2026-12-21T01:00"), end)
        assertEquals(FILTER_ALL, ended.set)
        assertNull(QuietHours.step(QuietHours.PRIORITY, FILTER_ALL, ended.state, at("2026-12-21T03:00"), end).set)
        assertEquals(FILTER_PRIORITY, QuietHours.step(QuietHours.PRIORITY, FILTER_ALL, QuietState(), at("2026-12-21T23:00"), at("2026-12-22T07:00")).set)
        // The user switched Do Not Disturb off themselves at 02:00: it is not switched back on, nor "put back" at 07:00.
        val changed = QuietHours.step(QuietHours.PRIORITY, FILTER_ALL, holding, at("2026-12-21T02:00"), end)
        assertNull(changed.set)
        assertNull(QuietHours.step(QuietHours.PRIORITY, FILTER_ALL, changed.state, at("2026-12-21T04:00"), end).set)
        assertNull(QuietHours.step(0, FILTER_ALL, changed.state, end, null).set)
        // Turning the schedule off while it holds Do Not Disturb puts the mode found back at once.
        assertEquals(FILTER_ALL, QuietHours.endNow(0, FILTER_PRIORITY, holding, at("2026-12-21T01:00"), null).set)
        assertEquals("Quiet hours start now (Priority only until 07:00): turn on Do Not Disturb.",
            QuietHours.changeMessage(QuietHours.PRIORITY, end, switched = false))
    }

    @Test fun refusesBadInputWithFriendlyMessages() {
        fun msg(vararg c: Pair<String, String>) = assertThrows(InputError::class.java) { run("12:00", *c) }.message
        assertEquals("The mode on line 1: write priority only, alarms only or total silence (not \"quiet\").", msg("rules" to "every day, 23:00, 07:00, quiet"))
        assertEquals("Line 1: The quiet hours 22:00 to 22:00 start and end at the same time. For a whole day, use 00:00 to 23:59.",
            msg("rules" to "Mon, 22:00, 22:00, priority"))
        assertEquals("The end time on line 2 is not a real time. Use hours 0 to 23 and minutes 0 to 59, like 19:05.",
            msg("rules" to "$RULE_EXAMPLE\nMon, 22:00, 25:00, total"))
        assertEquals("The days on line 1: \"funday\" is not a day. Use names like Mon, Tue or a range like Mon-Fri.", msg("rules" to "Funday, 22:00, 06:00, alarms"))
        assertEquals("Line 1: write days, start, end and mode, like \"$RULE_EXAMPLE\".", msg("rules" to "22:00, 06:00, alarms"))
        assertEquals("The number of days must be at most 14.", msg("days" to "30"))
        assertTrue(msg("rules" to " ")!!.startsWith("Add at least one rule"))
        // Days with commas and a 12-hour clock read fine.
        val r = parseRules("Study: Mon, Wed, Fri, 7 pm, 9:30 pm, alarms").single()
        assertEquals(listOf(1140, 1290, QuietHours.ALARMS, 3), listOf(r.start, r.end, r.level, r.days.size))
    }
}
