package com.smallapps.donotdisturbscheduler

import android.content.Intent
import android.os.Build
import android.os.Handler
import android.os.Looper
import android.view.View
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.view.ViewGroup.LayoutParams.WRAP_CONTENT
import android.widget.Button
import android.widget.LinearLayout
import android.widget.TextView
import com.smallapps.common.InputError
import com.smallapps.common.Permissions
import com.smallapps.common.QuietHours
import com.smallapps.common.QuietRule
import com.smallapps.common.QuietSwitch
import com.smallapps.common.ReminderEngine
import com.smallapps.common.SpecActivity
import java.time.LocalDateTime

/**
 * The live part: turns the schedule on or off, shows what the phone's Do Not Disturb is doing, and has an "End quiet hours
 * now" button. Switching happens in QuietSwitch (shared reminder alarms); the schedule maths is in QuietHours and Logic.kt.
 * Rules typed in the form are applied only when the user presses Turn on or Apply, never half-typed.
 */
class MainActivity : SpecActivity() {
    override val spec = buildSpec()

    private val ui = Handler(Looper.getMainLooper())
    private lateinit var statusView: TextView
    private lateinit var detailView: TextView
    private lateinit var switchBtn: Button
    private lateinit var applyBtn: Button
    private lateinit var endBtn: Button
    private lateinit var offBtn: Button
    private lateinit var accessBox: LinearLayout
    private lateinit var notifyBlocked: LinearLayout
    private var problem: String? = null

    private val tick = object : Runnable {
        override fun run() { show(); ui.postDelayed(this, 30_000) }
    }

    private fun formRules(): List<QuietRule>? = try {
        parseRules(currentValues()["rules"]).also { problem = null }
    } catch (e: InputError) {
        problem = e.message; null
    }

    override fun liveView(): View {
        val box = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        statusView = text("", 16f, ink, bold = true)
        box.addView(statusView)
        detailView = text("", 14f, muted).apply { setPadding(0, dp(4), 0, dp(4)) }
        box.addView(detailView)

        accessBox = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL; visibility = View.GONE
            setPadding(dp(10), dp(8), dp(10), dp(8)); background = rounded(brandSoft)
        }
        accessBox.addView(text("To switch Do Not Disturb by itself, this app needs \"Do Not Disturb access\", which you allow on a page in " +
            "the phone's Settings. Without it the schedule still works as reminders: a notification at each start and end tells you " +
            "to switch Do Not Disturb yourself.", 13f, ink))
        accessBox.addView(compactButton("Open Do Not Disturb access") { openAccess() }, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        box.addView(accessBox, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(6) })

        notifyBlocked = permissionNotice("Notifications are blocked for this app, so start and end notices cannot show. Allow notifications, or press Ask again.") {
            requestPermission(Permissions.POST_NOTIFICATIONS) { show() }
        }
        box.addView(notifyBlocked)

        val row = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        switchBtn = compactButton("Turn schedule on") { if (QuietSwitch.isOn(this)) turnOff() else turnOn() }
        row.addView(switchBtn, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        applyBtn = compactButton("Apply changes") { apply() }
        row.addView(applyBtn, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        box.addView(row, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(6) })
        endBtn = compactButton("End quiet hours now") { QuietSwitch.endNow(this); show() }
        box.addView(endBtn, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        offBtn = compactButton("Turn Do Not Disturb off") {
            QuietSwitch.endNow(this)
            QuietSwitch.setFilter(this, QuietHours.FILTER_ALL)
            show()
        }
        box.addView(offBtn, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        box.addView(text("The schedule runs on this phone only; nothing is sent anywhere. Android may switch a few minutes late to save " +
            "battery. It comes back after a restart. Turning the schedule off puts back the mode it found.", 12f, muted))
        show()
        return box
    }

    private fun openAccess() {
        try { startActivity(Intent(QuietSwitch.ACCESS_SETTINGS)) } catch (e: Exception) { openAppSettings() }
    }

    private fun turnOn() {
        val rules = formRules() ?: run { show(); return }
        if (Build.VERSION.SDK_INT >= 33 && !hasPermission(Permissions.POST_NOTIFICATIONS)) {
            requestPermission(Permissions.POST_NOTIFICATIONS) { QuietSwitch.turnOn(this, rules); show() }
        } else {
            QuietSwitch.turnOn(this, rules)
            show()
        }
    }

    private fun turnOff() {
        QuietSwitch.turnOff(this)
        show()
    }

    private fun apply() {
        val rules = formRules() ?: run { show(); return }
        QuietSwitch.update(this, rules)
        show()
    }

    private fun show() {
        if (!::statusView.isInitialized) return
        val on = QuietSwitch.isOn(this)
        val access = QuietSwitch.accessGranted(this)
        val current = QuietSwitch.currentFilter(this)
        val saved = QuietSwitch.rules(this)
        val form = formRules()
        val now = LocalDateTime.now()
        val state = QuietSwitch.state(this)
        val level = if (on) QuietHours.levelAt(saved, now) else 0
        val skipped = state.skipUntil?.let { now.isBefore(it) } == true

        statusView.text = when {
            !on -> "Schedule is OFF: Do Not Disturb is not switched"
            level > 0 && skipped -> "Schedule is ON: quiet hours ended early until ${clock(state.skipUntil!!, now.toLocalDate())}"
            level > 0 -> "Schedule is ON: quiet now, ${nowText(saved, now)}"
            else -> "Schedule is ON: not quiet now"
        }
        statusView.setTextColor(if (on) brand else muted)
        val lines = ArrayList<String>()
        if (on) lines += "Next: ${nextText(saved, now)}"
        lines += "Do Not Disturb on this phone now: ${QuietHours.filterName(current)}"
        if (state.ours != 0 && current == state.ours) lines += "Set by this schedule; it goes back to ${QuietHours.filterName(state.found)} when quiet hours end."
        lines += if (access) "Do Not Disturb access: allowed, so the app switches it at the rule times."
        else "Do Not Disturb access: not allowed, so you get a notification to switch it yourself."
        if (on && state.ours != 0 && !access) lines += "Access was taken away while quiet hours were on: switch Do Not Disturb off yourself in quick settings."
        if (on && form != null && QuietHours.encode(form) != QuietHours.encode(saved)) lines += "The rules below have changes: press Apply changes to use them."
        problem?.let { lines += "Fix the rules below: $it" }
        detailView.text = lines.joinToString("\n")
        detailView.setTextColor(if (problem != null) err else muted)

        switchBtn.text = if (on) "Turn schedule off" else "Turn schedule on"
        applyBtn.visibility = if (on) View.VISIBLE else View.GONE
        endBtn.visibility = if (on && level > 0 && !skipped) View.VISIBLE else View.GONE
        // From Android 15 an app can switch off only its own Do Not Disturb rule, not one the user turned on.
        val canTurnOff = Build.VERSION.SDK_INT < 35 || state.ours != 0
        offBtn.visibility = if (access && canTurnOff && current != QuietHours.FILTER_ALL && current != QuietHours.FILTER_UNKNOWN &&
            endBtn.visibility != View.VISIBLE) View.VISIBLE else View.GONE
        accessBox.visibility = if (!access) View.VISIBLE else View.GONE
        notifyBlocked.visibility = if (on && ReminderEngine.notificationsBlocked(this)) View.VISIBLE else View.GONE
    }

    override fun onResume() {
        super.onResume()
        // Back from the access page (or after a while away): apply the schedule for the time now.
        if (QuietSwitch.isOn(this)) QuietSwitch.run(this)
        ui.removeCallbacks(tick)
        ui.post(tick)
    }

    override fun onPause() {
        ui.removeCallbacks(tick)
        super.onPause()
    }

    override fun onReset() {
        // Reset turns the schedule off, which puts back the Do Not Disturb mode it found.
        QuietSwitch.turnOff(this)
        ui.removeCallbacksAndMessages(null)
    }
}
