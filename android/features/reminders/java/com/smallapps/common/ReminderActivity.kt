package com.smallapps.common

import android.os.Build
import android.os.Handler
import android.os.Looper
import android.view.View
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.view.ViewGroup.LayoutParams.WRAP_CONTENT
import android.widget.Button
import android.widget.LinearLayout
import android.widget.TextView

/**
 * A [SpecActivity] with the shared reminder controls (the app's features.txt must list "reminders").
 *
 * The app gives its reminder plans for the form's values in [reminderPlans] (a pure function in its Logic.kt),
 * wraps its spec with [withReminders] so the saved schedule follows the form, and puts [reminderPanel] in its
 * live view. The panel shows clearly whether reminders are on and when the next one comes, has one button that
 * turns them on (asking for the notification permission on Android 13+) or off (cancelling every alarm), and
 * a notice with "Open settings" while notifications are blocked. Reset turns reminders off.
 */
abstract class ReminderActivity : SpecActivity() {
    /** The reminder plans for these form values; an [InputError] when the form has a mistake. */
    protected abstract fun reminderPlans(values: Map<String, String>): List<ReminderPlan>

    private var statusView: TextView? = null
    private var switchButton: Button? = null
    private var blockedNotice: LinearLayout? = null
    private var formProblem: String? = null
    private val clock = Handler(Looper.getMainLooper())
    private val tick = object : Runnable {
        override fun run() { showStatus(); clock.postDelayed(this, 30_000) }
    }

    /** [s] with its compute also passing the form's values to the reminders (saved while they are on). */
    protected fun withReminders(s: AppSpec): AppSpec = AppSpec(s.title, s.tagline, s.fields) { v -> formChanged(v); s.compute(v) }

    private fun plansFrom(values: Map<String, String>): List<ReminderPlan> =
        reminderPlans(values).also { Reminders.checkDailyLimit(it) }

    private fun formChanged(values: Map<String, String>) {
        formProblem = try {
            val plans = plansFrom(values)
            if (ReminderEngine.isOn(this, storageScope)) ReminderEngine.update(this, plans, storageScope)
            null
        } catch (e: InputError) {
            e.message
        }
        showStatus()
    }

    /** The reminder controls, for the app's liveView. */
    protected fun reminderPanel(): View {
        val box = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        statusView = text("", 15f, ink).also { box.addView(it) }
        blockedNotice = permissionNotice("Notifications are blocked for this app, so reminders cannot show. " +
            "Allow ${Permissions.describe(Permissions.POST_NOTIFICATIONS)} in Settings, or press Ask again.") {
            requestPermission(Permissions.POST_NOTIFICATIONS) { showStatus() }
        }.also { box.addView(it) }
        switchButton = compactButton("") { if (ReminderEngine.isOn(this, storageScope)) turnOff() else turnOn() }.also {
            box.addView(it, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(4) })
        }
        box.addView(text("Reminders are set on this phone only; nothing is sent anywhere. To save battery, Android may show " +
            "one a few minutes late. They come back after a restart. If none come, allow this app in the phone's battery settings.", 12f, muted))
        showStatus()
        return box
    }

    private fun turnOn() {
        val plans = try { plansFrom(currentValues()) } catch (e: InputError) {
            formProblem = e.message; showStatus(); return
        }
        if (Reminders.next(plans, ReminderEngine.local(System.currentTimeMillis())) == null) {
            statusView?.text = "There is nothing left to remind you about with these settings."
            return
        }
        if (Build.VERSION.SDK_INT >= 33 && !hasPermission(Permissions.POST_NOTIFICATIONS)) {
            requestPermission(Permissions.POST_NOTIFICATIONS) { allowed -> if (allowed) start() else showStatus(refused = true) }
        } else start()
    }

    private fun start() {
        val plans = try { plansFrom(currentValues()) } catch (e: InputError) {
            formProblem = e.message; showStatus(); return
        }
        ReminderEngine.turnOn(this, plans, storageScope)
        showStatus()
    }

    private fun turnOff() {
        ReminderEngine.turnOff(this, storageScope)
        showStatus()
    }

    private fun showStatus(refused: Boolean = false) {
        val status = statusView ?: return
        val on = ReminderEngine.isOn(this, storageScope)
        val blocked = ReminderEngine.notificationsBlocked(this)
        val lines = ArrayList<String>()
        if (on) {
            val now = System.currentTimeMillis()
            val plans = ReminderEngine.plans(this, storageScope)
            val next = Reminders.next(plans, ReminderEngine.local(now))
            lines += "Reminders are ON."
            lines += if (next == null) "No reminder is left with these settings (every course has ended)."
            else "Next: ${plans[next.first].title}, ${Reminders.describeWhen(next.second, ReminderEngine.local(now))}."
            lines += "Up to ${Reminders.busiestDay(plans)} reminders a day."
            formProblem?.let { lines += "The form has a mistake, so reminders keep the last good settings: $it" }
        } else {
            lines += "Reminders are OFF. Nothing will notify you."
            if (refused) lines += "Reminders need permission to show notifications."
            formProblem?.let { lines += "Fix the form before turning reminders on: $it" }
        }
        status.text = lines.joinToString("\n")
        status.setTextColor(if (on && !blocked) brand else if (on || refused) err else muted)
        switchButton?.text = if (on) "Turn reminders off" else "Turn reminders on"
        blockedNotice?.visibility = if ((on && blocked) || refused) View.VISIBLE else View.GONE
    }

    override fun onResume() {
        super.onResume()
        // Sets the alarm again in case Android dropped it (after "Force stop", or a backup restored on a new phone).
        if (ReminderEngine.isOn(this, storageScope)) ReminderEngine.run(this, storageScope)
        clock.removeCallbacks(tick)
        clock.post(tick)
    }

    override fun onPause() {
        clock.removeCallbacks(tick)
        super.onPause()
    }

    override fun onReset() {
        ReminderEngine.turnOff(this, storageScope)
    }
}
