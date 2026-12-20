package com.smallapps.common

import android.app.AlarmManager
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.content.SharedPreferences
import java.time.LocalDateTime

/**
 * A Do Not Disturb schedule, for an app with the shared reminders feature (the schedule maths is [QuietHours], pure and tested).
 *
 * One inexact alarm (the reminder engine's, on [ReminderReceiver]) wakes [run] at the next change of the quiet level; [run]
 * works out the level for the time now (so a late alarm still does the right thing) and, when the user has granted
 * "Do Not Disturb access", switches NotificationManager.setInterruptionFilter (Android 6+, reached by reflection), remembering
 * the mode it found and putting it back when the quiet hours end, unless the user changed it meanwhile. Without that access it
 * shows a notification at each start and end instead, telling the user to switch Do Not Disturb themselves.
 * Turning the schedule off, or "End quiet hours now", puts the mode found back at once.
 */
object QuietSwitch {
    const val ACTION_QUIET = "com.smallapps.common.QUIET"
    /** Settings.ACTION_NOTIFICATION_POLICY_ACCESS_SETTINGS (Android 6+). */
    const val ACCESS_SETTINGS = "android.settings.NOTIFICATION_POLICY_ACCESS_SETTINGS"
    private const val PREFS = "quiet"
    private const val ALARM_REQUEST = 7310
    private const val NOTIFY_ID = 7700

    private fun prefs(c: Context): SharedPreferences = c.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
    private fun nm(c: Context) = c.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager

    fun isOn(c: Context): Boolean = prefs(c).getBoolean("on", false)
    fun rules(c: Context): List<QuietRule> = QuietHours.decode(prefs(c).getString("rules", null))
    fun state(c: Context): QuietState = QuietHours.decodeState(prefs(c).getString("state", null))

    /** Whether the user has allowed this app on the "Do Not Disturb access" settings page. */
    fun accessGranted(c: Context): Boolean = try {
        NotificationManager::class.java.getMethod("isNotificationPolicyAccessGranted").invoke(nm(c)) == true
    } catch (e: Exception) { false }

    /** The phone's Do Not Disturb mode now (QuietHours.FILTER_*), or 0 when it cannot be read. */
    fun currentFilter(c: Context): Int = try {
        NotificationManager::class.java.getMethod("getCurrentInterruptionFilter").invoke(nm(c)) as Int
    } catch (e: Exception) { QuietHours.FILTER_UNKNOWN }

    /**
     * Puts back the mode found when quiet hours started. From Android 15 the app's switch is its own Do Not Disturb rule, kept
     * apart from the user's own, so switching that rule off (FILTER_ALL) is what puts back the user's mode; before Android 15
     * there is one global mode, so the mode found is set again.
     */
    private fun putBack(c: Context, found: Int): Boolean =
        setFilter(c, if (android.os.Build.VERSION.SDK_INT >= 35) QuietHours.FILTER_ALL else found)

    /** Switches the phone's Do Not Disturb mode; false when Android refused (no access). */
    fun setFilter(c: Context, filter: Int): Boolean = try {
        NotificationManager::class.java.getMethod("setInterruptionFilter", Int::class.javaPrimitiveType).invoke(nm(c), filter)
        true
    } catch (e: Exception) { false }

    private fun now(): LocalDateTime = ReminderEngine.local(System.currentTimeMillis())

    fun turnOn(c: Context, rules: List<QuietRule>) {
        prefs(c).edit().putBoolean("on", true).putString("rules", QuietHours.encode(rules)).putInt("lastLevel", -1).commit()
        ReminderEngine.ensureChannel(c)
        run(c)
    }

    /** New rules from the form: saved, and while the schedule is on, applied now (ending quiet hours that no longer apply). */
    fun update(c: Context, rules: List<QuietRule>) {
        val text = QuietHours.encode(rules)
        if (text == prefs(c).getString("rules", null)) return
        prefs(c).edit().putString("rules", text).commit()
        if (isOn(c)) run(c)
    }

    /** Turns the schedule off: the mode found is put back (if this app set Do Not Disturb) and the alarm is cancelled. */
    fun turnOff(c: Context) {
        release(c, 0)
        prefs(c).edit().putBoolean("on", false).remove("state").putInt("lastLevel", -1).commit()
        (c.getSystemService(Context.ALARM_SERVICE) as AlarmManager).cancel(alarmIntent(c))
    }

    /** "End quiet hours now": the mode found is put back, and the schedule waits until these quiet hours are over. */
    fun endNow(c: Context) {
        val t = now()
        val rules = rules(c)
        release(c, if (isOn(c)) QuietHours.levelAt(rules, t) else 0)
        run(c)
    }

    private fun release(c: Context, level: Int) {
        val t = now()
        val step = QuietHours.endNow(level, currentFilter(c), state(c), t, QuietHours.quietUntil(rules(c), t))
        val set = step.set
        if (set != null && !putBack(c, set)) return
        prefs(c).edit().putString("state", QuietHours.encodeState(step.state)).commit()
    }

    /**
     * Applies the schedule for the time now and sets the alarm for the next change. [fromAlarm] is true when the alarm woke it,
     * the only time it posts a notification about the change. Never throws.
     */
    fun run(c: Context, fromAlarm: Boolean = false) {
        try {
            val p = prefs(c)
            val rules = rules(c)
            if (!p.getBoolean("on", false) || rules.isEmpty()) {
                (c.getSystemService(Context.ALARM_SERVICE) as AlarmManager).cancel(alarmIntent(c))
                return
            }
            val nowMs = System.currentTimeMillis()
            val t = ReminderEngine.local(nowMs)
            val level = QuietHours.levelAt(rules, t)
            val until = QuietHours.quietUntil(rules, t)
            val access = accessGranted(c)
            var switched = false
            if (access) {
                val step = QuietHours.step(level, currentFilter(c), state(c), t, until)
                val set = step.set
                // At the end of quiet hours (level 0) the switch is a putting back; otherwise it is the rule's own mode.
                val ok = set == null || (if (level == 0) putBack(c, set) else setFilter(c, set))
                if (ok) p.edit().putString("state", QuietHours.encodeState(step.state)).commit()
                switched = ok && set != null
            }
            val last = p.getInt("lastLevel", -1)
            if (fromAlarm && last != -1 && last != level && (switched || !access)) {
                ReminderEngine.notifyNow(c, NOTIFY_ID, "Quiet hours", QuietHours.changeMessage(level, until, switched), nowMs)
            }
            p.edit().putInt("lastLevel", level).commit()
            val next = QuietHours.nextChange(rules, t)
            val at = if (next != null) Reminders.alarmAt(nowMs, ReminderEngine.epochMs(next.first)) else nowMs + 12 * 3_600_000L
            ReminderEngine.setAlarm(c, at, alarmIntent(c))
        } catch (e: Exception) {
            // Never crash the phone's alarm; the next app start or restart applies the schedule again.
        }
    }

    private fun alarmIntent(c: Context): PendingIntent =
        PendingIntent.getBroadcast(c, ALARM_REQUEST, Intent(c, ReminderReceiver::class.java).setAction(ACTION_QUIET),
            PendingIntent.FLAG_UPDATE_CURRENT or ReminderEngine.immutable())
}
