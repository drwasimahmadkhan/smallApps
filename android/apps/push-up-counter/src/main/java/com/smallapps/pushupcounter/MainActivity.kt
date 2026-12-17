package com.smallapps.pushupcounter

import android.content.Context
import android.hardware.Sensor
import android.hardware.SensorEvent
import android.hardware.SensorEventListener
import android.hardware.SensorManager
import android.os.SystemClock
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.view.ViewGroup.LayoutParams.WRAP_CONTENT
import android.view.WindowManager
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.TextView
import com.smallapps.common.FieldType
import com.smallapps.common.SpecActivity
import java.time.LocalDate

class MainActivity : SpecActivity(), SensorEventListener {
    override val spec = buildSpec()

    private var sensors: SensorManager? = null
    private var proximity: Sensor? = null
    private val counter = RepCounter()
    private var counting = false
    private var resetting = false
    private lateinit var big: TextView
    private lateinit var status: TextView
    private lateinit var startStop: Button

    override fun liveView(): View {
        counter.set(store().getInt("count", 0))
        val box = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        big = text("0", 72f, brand, bold = true).apply { gravity = Gravity.CENTER_HORIZONTAL }
        box.addView(big, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        status = text("", 14f, muted).apply { gravity = Gravity.CENTER_HORIZONTAL }
        box.addView(status, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        startStop = Button(this).apply { setOnClickListener { setCounting(!counting) } }
        box.addView(startStop, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(8) })
        val row = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        fun add(label: String, act: () -> Unit) = row.addView(Button(this).apply { text = label; setOnClickListener { act() } },
            LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        add("+1") { counter.set(counter.count + 1); show() }
        add("−1") { counter.set(counter.count - 1); show() }
        add("Save set") { saveSet() }
        add("Clear") { counter.set(0); show() }
        box.addView(row)
        val sm = getSystemService(Context.SENSOR_SERVICE) as SensorManager
        proximity = sm.getDefaultSensor(Sensor.TYPE_PROXIMITY)
        if (proximity != null) sensors = sm
        show()
        return box
    }

    private fun show() {
        big.text = "${counter.count}"
        startStop.text = if (counting) "Stop counting" else "Start counting"
        status.text = when {
            proximity == null -> "No proximity sensor on this phone: tap +1 for each push-up."
            counting -> "Counting. Phone on the floor under your chest, screen up. The screen stays on."
            else -> "Tap Start, put the phone under your chest, and go."
        }
    }

    private fun setCounting(on: Boolean) {
        counting = on && proximity != null
        if (counting) {
            window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
            sensors?.registerListener(this, proximity, SensorManager.SENSOR_DELAY_UI)
        } else {
            window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
            sensors?.unregisterListener(this)
        }
        show()
    }

    /** Adds the counted set to today's line of the log below (which recomputes the result), then starts a new set. */
    private fun saveSet() {
        if (counter.count <= 0) return
        val edits = ArrayList<EditText>()
        fun walk(v: View) { if (v is EditText) edits.add(v) else if (v is ViewGroup) for (k in 0 until v.childCount) walk(v.getChildAt(k)) }
        walk(window.decorView)
        val ids = spec.fields.filter { it.type != FieldType.SELECT && it.type != FieldType.CHECK }.map { it.id }
        val box = edits.getOrNull(ids.indexOf("log")) ?: return
        box.setText(addSet(box.text.toString(), LocalDate.now(), counter.count))
        counter.set(0)
        show()
    }

    override fun onReset() {
        resetting = true
        store().edit().clear().apply()
    }

    override fun onPause() {
        super.onPause()
        if (counting) setCounting(false)
        if (!resetting) store().edit().putInt("count", counter.count).apply()
    }

    override fun onAccuracyChanged(sensor: Sensor?, accuracy: Int) {}

    override fun onSensorChanged(event: SensorEvent) {
        val p = proximity ?: return
        if (event.sensor.type != Sensor.TYPE_PROXIMITY) return
        if (counter.feed(SystemClock.elapsedRealtime(), isNear(event.values[0].toDouble(), p.maximumRange.toDouble()))) show()
    }
}
