package com.smallapps.batteryinfo

import android.content.Intent
import android.content.IntentFilter
import android.os.BatteryManager
import android.os.Handler
import android.os.Looper
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.view.ViewGroup.LayoutParams.WRAP_CONTENT
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.TextView
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.SpecActivity
import java.util.Calendar

class MainActivity : SpecActivity() {
    override val spec = buildSpec()

    private val ticker = Handler(Looper.getMainLooper())
    private val poll = object : Runnable {
        override fun run() { readBattery(); ticker.postDelayed(this, 5000) }
    }
    private lateinit var big: TextView
    private lateinit var details: TextView
    private var level: Int? = null

    override fun liveView(): View {
        val box = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        big = text("—", 36f, brand, bold = true).apply { gravity = Gravity.CENTER_HORIZONTAL }
        box.addView(big, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        details = text("", 14f, ink).apply { setPadding(0, dp(6), 0, 0) }
        box.addView(details)
        box.addView(Button(this).apply { text = "Add reading to the log"; setOnClickListener { addReading() } },
            LinearLayout.LayoutParams(WRAP_CONTENT, WRAP_CONTENT).apply { topMargin = dp(6) })
        return box
    }

    private fun readBattery() {
        val i: Intent = registerReceiver(null, IntentFilter(Intent.ACTION_BATTERY_CHANGED)) ?: run {
            details.text = "Android did not report the battery."
            return
        }
        val pct = percent(i.getIntExtra(BatteryManager.EXTRA_LEVEL, -1), i.getIntExtra(BatteryManager.EXTRA_SCALE, -1))
        level = pct
        big.text = if (pct == null) "—" else "$pct%"
        val lines = ArrayList<String>()
        lines += "Status: " + statusLabel(i.getIntExtra(BatteryManager.EXTRA_STATUS, -1)) + " · " + pluggedLabel(i.getIntExtra(BatteryManager.EXTRA_PLUGGED, -1))
        lines += "Health (as Android reports it): " + healthLabel(i.getIntExtra(BatteryManager.EXTRA_HEALTH, -1))
        val tenths = i.getIntExtra(BatteryManager.EXTRA_TEMPERATURE, Int.MIN_VALUE)
        if (tenths != Int.MIN_VALUE) {
            val c = tenths / 10.0
            lines += "Temperature: ${Num.fmt(c, 1)} °C (${Num.fmt(c * 9 / 5 + 32, 1)} °F), ${temperatureNote(c)}"
        }
        val mv = i.getIntExtra(BatteryManager.EXTRA_VOLTAGE, -1)
        if (mv > 0) lines += "Voltage: ${Num.fmt(mv / 1000.0, 2)} V"
        i.getStringExtra(BatteryManager.EXTRA_TECHNOLOGY)?.takeIf { it.isNotBlank() }?.let { lines += "Type: $it" }
        details.text = lines.joinToString("\n")
    }

    /** Adds "HH:MM, percent" for now to the readings box below, which recomputes the result. */
    private fun addReading() {
        val pct = level ?: return
        val edits = ArrayList<EditText>()
        fun walk(v: View) { if (v is EditText) edits.add(v) else if (v is ViewGroup) for (k in 0 until v.childCount) walk(v.getChildAt(k)) }
        walk(window.decorView)
        val ids = spec.fields.filter { it.type != FieldType.SELECT && it.type != FieldType.CHECK }.map { it.id }
        val box = edits.getOrNull(ids.indexOf("log")) ?: return
        val now = Calendar.getInstance()
        box.setText(appendReading(box.text.toString(), now.get(Calendar.HOUR_OF_DAY), now.get(Calendar.MINUTE), pct))
    }

    override fun onResume() {
        super.onResume()
        ticker.post(poll)
    }

    override fun onPause() {
        super.onPause()
        ticker.removeCallbacks(poll)
    }
}
