package com.smallapps.todoandtasks

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + ("today" to "2026-12-16") + m) }

    @Test fun defaults() {
        // Today 16 Dec, remind 2 days: electricity (15 Dec) is 1 day late, plumber is due today,
        // shoes (17 Dec, 1 day) and bus tickets (18 Dec, 2 days) fall in the reminder window, token tax (31 Dec) is 15 days away.
        val o = run()
        assertEquals("Pay electricity bill", o.items[0].second)
        assertEquals("Call plumber about leaking tap", o.items[1].second)
        assertEquals("Coming up in the next 2 days", o.items[2].first)
        assertEquals("Buy school shoes for Ali, Book bus tickets to Lahore", o.items[2].second)
        assertEquals("6 (2 high priority)", o.items[3].second)
        assertEquals("1 of 7", o.items[4].second)
        assertEquals(6, o.rows.size)
        assertEquals(listOf("Pay electricity bill", "2026-12-15", "High", "Overdue 1 day"), o.rows[0])
        assertEquals("Remind: due in 1 day", o.rows[2][3])
        assertEquals(listOf("Renew car token tax", "2026-12-31", "Normal", "Due in 15 days"), o.rows[4])
        assertEquals(listOf("Clean the fridge", "—", "Normal", "No date"), o.rows[5])
    }

    @Test fun showDoneAndNoReminders() {
        val o = run(mapOf("showDone" to "true", "remind" to "0"))
        assertEquals(7, o.rows.size); assertEquals("Done", o.rows[6][3])
        assertEquals("Off", o.items[2].second)
        // With no reminder window, shoes (1 day away) is just "Due in 1 day".
        assertEquals("Due in 1 day", o.rows.first { it[0].startsWith("Buy school") }[3])
    }

    @Test fun sortsByPriorityOnSameDay() {
        val o = run(mapOf("tasks" to "Low job, 2026-12-20, low\nUrgent job, 2026-12-20, URGENT\nPlain job, 2026-12-20"))
        assertEquals(listOf("Urgent job", "Plain job", "Low job"), o.rows.map { it[0] })
        assertEquals("None", o.items[0].second)
    }

    @Test fun parsing() {
        val t = parseTasks("Fix fan, low, 2026-1-5, done\nCall Ammi")
        assertEquals("2026-01-05", t[0].due.toString()); assertEquals(3, t[0].priority); assertTrue(t[0].done)
        assertEquals(null, t[1].due); assertEquals(2, t[1].priority)
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { parseTasks("") }
        assertThrows(InputError::class.java) { parseTasks(", 2026-12-01") }
        assertThrows(InputError::class.java) { parseTasks("Pay rent, 2026-02-30") }
        assertThrows(InputError::class.java) { parseTasks("Pay rent, 18-12-2026") }
        assertThrows(InputError::class.java) { parseTasks("Pay rent, 2026-12-01, 2026-12-02") }
        val e = assertThrows(InputError::class.java) { run(mapOf("remind" to "-1")) }
        assertTrue(e.message!!.contains("Reminder days"))
    }
}
