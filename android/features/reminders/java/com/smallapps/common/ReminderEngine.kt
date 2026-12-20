package com.smallapps.common

import android.annotation.SuppressLint
import android.app.AlarmManager
import android.app.Notification
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.SharedPreferences
import android.os.Build
import java.time.Instant
import java.time.LocalDate
import java.time.LocalDateTime
import java.time.ZoneId

/**
 * The phone's alarm for the next reminder: shows what is due and sets the following alarm. Added to an app's
 * manifest (not exported) when its features.txt lists "reminders"; only the app's own explicit alarm reaches it.
 */
class ReminderReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        when (intent.action) {
            ReminderEngine.ACTION_FIRE -> ReminderEngine.run(context)
            PlaceWatch.ACTION_PLACE -> PlaceWatch.onAlert(context, intent)
            QuietSwitch.ACTION_QUIET -> QuietSwitch.run(context, fromAlarm = true)
        }
    }
}

/**
 * Sets the reminder alarm again after the phone restarts (Android forgets alarms then), after an app update, and
 * after the clock or time zone changes (reminders follow the phone's local time). Exported only so the system's
 * protected broadcasts reach it; every other action is ignored.
 */
class ReminderRestartReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        when (intent.action) {
            Intent.ACTION_BOOT_COMPLETED, Intent.ACTION_MY_PACKAGE_REPLACED,
            Intent.ACTION_TIME_CHANGED, Intent.ACTION_TIMEZONE_CHANGED -> {
                ReminderEngine.run(context)
                // Apps without places or quiet hours have nothing saved, so these do nothing there.
                PlaceWatch.restore(context)
                QuietSwitch.run(context)
            }
        }
    }
}

/**
 * Shared reminder notifications that fire while the app is closed (an app opts in with "reminders" in its
 * features.txt). The app gives a list of [ReminderPlan]s; the schedule maths is in [Reminders] (pure, tested).
 *
 * How it works: the plans and the on/off state are kept in SharedPreferences ("reminders"). One inexact alarm
 * (setAndAllowWhileIdle, so no exact-alarm permission is needed and it still fires while the phone dozes) wakes
 * [ReminderReceiver], which shows the reminders that are due, at most one per plan and never one more than
 * [Reminders.GRACE_MINUTES] late, and sets the alarm for the next one. Far reminders are approached in halves
 * ([Reminders.alarmAt]) so Android's inexact delivery is at most about 15 minutes late. No more than
 * [Reminders.MAX_PER_DAY] notifications a day are shown. Nothing is sent anywhere; turning reminders off cancels the alarm.
 */
object ReminderEngine {
    const val ACTION_FIRE = "com.smallapps.common.REMINDER"
    private const val PREFS = "reminders"
    private const val ALARM_REQUEST = 7302
    private const val OPEN_REQUEST = 7303
    private const val NOTIFY_BASE = 7400
    private const val CHANNEL = "reminders"

    private fun prefs(c: Context): SharedPreferences = c.getSharedPreferences(PREFS, Context.MODE_PRIVATE)

    private fun zone(): ZoneId = ZoneId.systemDefault()
    fun local(ms: Long): LocalDateTime = LocalDateTime.ofInstant(Instant.ofEpochMilli(ms), zone())
    private fun millis(t: LocalDateTime): Long = t.atZone(zone()).toInstant().toEpochMilli()

    /** Whether the user has turned reminders on. */
    fun isOn(c: Context): Boolean = prefs(c).getBoolean("on", false)

    /** The plans the alarm uses (the last good settings of the form). */
    fun plans(c: Context): List<ReminderPlan> = Reminders.decode(prefs(c).getString("plans", null))

    /** The next reminder of the saved plans, with its plan's index, or null when none is left. */
    fun next(c: Context, nowMs: Long = System.currentTimeMillis()): Pair<Int, LocalDateTime>? = Reminders.next(plans(c), local(nowMs))

    /** Turns reminders on with [plans]: reminders already past are not shown, the next one is scheduled. */
    fun turnOn(c: Context, plans: List<ReminderPlan>) {
        val now = System.currentTimeMillis()
        prefs(c).edit().putBoolean("on", true).putString("plans", Reminders.encode(plans)).putLong("last", now).commit()
        ensureChannel(c)
        schedule(c, plans, now)
    }

    /** New settings from the form: saved, and while reminders are on the alarm is set again for them. */
    fun update(c: Context, plans: List<ReminderPlan>) {
        val p = prefs(c)
        val text = Reminders.encode(plans)
        if (text == p.getString("plans", null)) return
        val now = System.currentTimeMillis()
        // Moving "last" to now: a reminder time the user has just moved into the past is not shown at once.
        p.edit().putString("plans", text).putLong("last", now).commit()
        if (p.getBoolean("on", false)) schedule(c, plans, now)
    }

    /** Turns reminders off and cancels the alarm. */
    fun turnOff(c: Context) {
        prefs(c).edit().putBoolean("on", false).commit()
        (c.getSystemService(Context.ALARM_SERVICE) as AlarmManager).cancel(alarmIntent(c))
    }

    /** Shows what is due and sets the next alarm; called by the receivers. Never throws. */
    fun run(c: Context) {
        try {
            val p = prefs(c)
            val plans = plans(c)
            if (!p.getBoolean("on", false) || plans.isEmpty()) {
                (c.getSystemService(Context.ALARM_SERVICE) as AlarmManager).cancel(alarmIntent(c))
                return
            }
            val now = System.currentTimeMillis()
            val since = minOf(p.getLong("last", now), now) // a clock moved back shows nothing old
            val nowLocal = local(now)
            val today = nowLocal.toLocalDate()
            val sentDay = p.getString("sentDay", null)?.let { runCatching { LocalDate.parse(it) }.getOrNull() }
            var count = if (sentDay == today) p.getInt("sentCount", 0) else 0
            for ((i, slot) in Reminders.due(plans, local(since), nowLocal)) {
                if (!Reminders.maySend(today, count, today)) break
                show(c, i, plans[i], slot)
                count++
            }
            p.edit().putLong("last", now).putString("sentDay", today.toString()).putInt("sentCount", count).commit()
            schedule(c, plans, now)
        } catch (e: Exception) {
            // A reminder must never crash the phone's alarm; the next app start or restart sets it again.
        }
    }

    private fun schedule(c: Context, plans: List<ReminderPlan>, nowMs: Long) {
        val am = c.getSystemService(Context.ALARM_SERVICE) as AlarmManager
        val pi = alarmIntent(c)
        val next = Reminders.next(plans, local(nowMs))
        if (next == null) { am.cancel(pi); return }
        setAlarm(c, Reminders.alarmAt(nowMs, millis(next.second)), pi)
    }

    /** The epoch milliseconds of a local time, for other parts of the reminder feature. */
    fun epochMs(t: LocalDateTime): Long = millis(t)

    /** Sets an inexact alarm that still fires while the phone dozes (no exact-alarm permission needed) for [pi] at [at]. */
    fun setAlarm(c: Context, at: Long, pi: PendingIntent) {
        val am = c.getSystemService(Context.ALARM_SERVICE) as AlarmManager
        try {
            // Android 6+: inexact but allowed while the phone dozes, and no exact-alarm permission is needed.
            AlarmManager::class.java.getMethod("setAndAllowWhileIdle", Int::class.javaPrimitiveType, Long::class.javaPrimitiveType, PendingIntent::class.java)
                .invoke(am, AlarmManager.RTC_WAKEUP, at, pi)
        } catch (e: Exception) {
            am.set(AlarmManager.RTC_WAKEUP, at, pi)
        }
    }

    /** PendingIntent.FLAG_IMMUTABLE (Android 6+, required from Android 12), read by name for the old local API stubs. */
    fun immutable(): Int = try { PendingIntent::class.java.getField("FLAG_IMMUTABLE").getInt(null) } catch (e: Exception) { 0 }

    private fun alarmIntent(c: Context): PendingIntent =
        PendingIntent.getBroadcast(c, ALARM_REQUEST, Intent(c, ReminderReceiver::class.java).setAction(ACTION_FIRE),
            PendingIntent.FLAG_UPDATE_CURRENT or immutable())

    /** The notification channel (Android 8+), made through reflection so this compiles against the old local API stubs. */
    fun ensureChannel(c: Context) {
        if (Build.VERSION.SDK_INT < 26) return
        try {
            val nm = c.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
            val cls = Class.forName("android.app.NotificationChannel")
            val channel = cls.getConstructor(String::class.java, CharSequence::class.java, Int::class.javaPrimitiveType)
                .newInstance(CHANNEL, "Reminders", 3) // IMPORTANCE_DEFAULT: sound, no pop-over
            NotificationManager::class.java.getMethod("createNotificationChannel", cls).invoke(nm, channel)
        } catch (e: Exception) { }
    }

    /** True when the user has blocked this app's notifications (or not allowed them yet on Android 13+). */
    fun notificationsBlocked(c: Context): Boolean = try {
        val nm = c.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
        NotificationManager::class.java.getMethod("areNotificationsEnabled").invoke(nm) == false
    } catch (e: Exception) { false }

    // The app asks for POST_NOTIFICATIONS (ReminderActivity) before reminders can be turned on, and features.txt adds it
    // to the manifest; without it Android 13+ simply drops the notification.
    private fun show(c: Context, index: Int, plan: ReminderPlan, slot: LocalDateTime) =
        notifyNow(c, NOTIFY_BASE + index.coerceIn(0, 99), plan.title, Reminders.messageFor(plan, slot), millis(slot))

    /**
     * Shows one notification on the shared reminders channel; tapping it opens the app. [id] 7400-7499 are the reminder
     * plans' own; other parts of the reminder feature use their own ids.
     */
    @SuppressLint("NotificationPermission", "MissingPermission")
    fun notifyNow(c: Context, id: Int, title: String, text: String, whenMs: Long = System.currentTimeMillis()) {
        ensureChannel(c)
        val nm = c.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
        val icon = c.resources.getIdentifier("ic_notify", "drawable", c.packageName).takeIf { it != 0 } ?: c.applicationInfo.icon
        @Suppress("DEPRECATION")
        val b = Notification.Builder(c)
            .setSmallIcon(icon)
            .setContentTitle(title)
            .setContentText(text)
            .setStyle(Notification.BigTextStyle().bigText(text))
            .setWhen(whenMs)
            .setAutoCancel(true)
        try { Notification.Builder::class.java.getMethod("setChannelId", String::class.java).invoke(b, CHANNEL) } catch (e: Exception) { }
        c.packageManager.getLaunchIntentForPackage(c.packageName)?.let { open ->
            open.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TOP)
            b.setContentIntent(PendingIntent.getActivity(c, OPEN_REQUEST, open, PendingIntent.FLAG_UPDATE_CURRENT or immutable()))
        }
        nm.notify(id, b.build())
    }
}
