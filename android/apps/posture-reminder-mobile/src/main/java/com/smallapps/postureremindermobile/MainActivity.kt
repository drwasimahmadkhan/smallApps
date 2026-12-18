package com.smallapps.postureremindermobile

import android.view.View
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.view.ViewGroup.LayoutParams.WRAP_CONTENT
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast
import com.smallapps.common.AppSpec
import com.smallapps.common.InputError
import com.smallapps.common.ReminderActivity
import com.smallapps.common.ReminderPlan
import com.smallapps.common.Reminders
import java.time.LocalDateTime
import java.util.Locale

class MainActivity : ReminderActivity() {
    private var tipView: TextView? = null

    override val spec = withReminders(buildSpec()).let { s ->
        AppSpec(s.title, s.tagline, s.fields) { v -> showTip(v); s.compute(v) }
    }

    override fun reminderPlans(values: Map<String, String>): List<ReminderPlan> = posturePlans(values)

    override fun liveView(): View {
        val box = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        tipView = text("", 16f, ink, bold = true).also { box.addView(it) }
        val row = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        row.addView(compactButton("Log 2-min stretch") { logStretch(2) }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        row.addView(compactButton("Log 5-min stretch") { logStretch(5) }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        box.addView(row, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(4); bottomMargin = dp(10) })
        box.addView(reminderPanel())
        return box
    }

    /** The tip the next nudge will show (each nudge takes the next tip in turn). */
    private fun showTip(v: Map<String, String>) {
        val view = tipView ?: return
        view.text = try {
            val plan = posturePlan(v)
            val now = LocalDateTime.now()
            val next = Reminders.next(listOf(plan), now)
            if (next == null) "Tip: ${TIPS[0]}"
            else "Next nudge ${Reminders.describeWhen(next.second, now)}:\n${Reminders.messageFor(plan, next.second)}"
        } catch (e: InputError) {
            "Tip: ${TIPS[0]}"
        }
    }

    private fun logStretch(minutes: Int) {
        val now = LocalDateTime.now()
        val line = "${now.toLocalDate()} ${String.format(Locale.US, "%02d:%02d", now.hour, now.minute)}, $minutes"
        val log = currentValues()["log"].orEmpty().trimEnd()
        setField("log", if (log.isEmpty()) line else "$log\n$line")
        Toast.makeText(this, "Logged: $line", Toast.LENGTH_SHORT).show()
    }

    override fun onResume() {
        super.onResume()
        showTip(currentValues())
    }
}
