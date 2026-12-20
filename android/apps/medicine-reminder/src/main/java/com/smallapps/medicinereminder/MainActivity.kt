package com.smallapps.medicinereminder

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

class MainActivity : ReminderActivity() {
    private var doseView: TextView? = null
    private var buttons: LinearLayout? = null
    private var asking: Pair<List<Medicine>, Dose>? = null

    override val spec = withReminders(buildSpec()).let { s ->
        AppSpec(s.title, s.tagline, s.fields) { v -> showDose(v); s.compute(v) }
    }

    override fun reminderPlans(values: Map<String, String>): List<ReminderPlan> = medicinePlans(values)

    override fun liveView(): View {
        val box = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        doseView = text("", 17f, ink, bold = true).also { box.addView(it) }
        buttons = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }.also { row ->
            row.addView(compactButton("Taken") { mark(true) }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
            row.addView(compactButton("Missed") { mark(false) }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
            box.addView(row, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { bottomMargin = dp(10) })
        }
        box.addView(reminderPanel())
        box.addView(text("A reminder only, never medical advice: it suggests no doses.", 12f, muted).apply { setPadding(0, dp(6), 0, 0) })
        return box
    }

    /** The dose to ask about now (real clock), from the typed list and log. */
    private fun showDose(v: Map<String, String>) {
        val view = doseView ?: return
        val now = LocalDateTime.now()
        asking = null
        try {
            val meds = parseMedicines(v["meds"])
            val log = parseLog(v["log"], now.toLocalDate())
            val dose = doseToLog(meds, log, now)
            if (dose != null) {
                asking = meds to dose
                view.text = "${meds[dose.med].name}, ${Reminders.describeWhen(dose.at, now)}: did you take it?"
            } else {
                val next = Reminders.next(medicinePlans(meds), now)
                view.text = if (next == null) "No dose to log now, and no dose is left (every course has ended)."
                else "No dose to log now. Next: ${meds[next.first].name}, ${Reminders.describeWhen(next.second, now)}."
            }
        } catch (e: InputError) {
            view.text = "Fix the list below to log doses here."
        }
        buttons?.visibility = if (asking != null) View.VISIBLE else View.GONE
    }

    private fun mark(taken: Boolean) {
        val (meds, dose) = asking ?: return
        asking = null
        buttons?.visibility = View.GONE // one tap logs one line
        val line = logLine(meds, dose, taken)
        val log = currentValues()["log"].orEmpty().trimEnd()
        setField("log", if (log.isEmpty()) line else "$log\n$line")
        Toast.makeText(this, "Logged: $line", Toast.LENGTH_SHORT).show()
    }

    override fun onResume() {
        super.onResume()
        showDose(currentValues())
    }
}
