package com.smallapps.stepcounter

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
import java.util.Locale

class MainActivity : SpecActivity(), SensorEventListener {
    override val spec = buildSpec()

    private var sensors: SensorManager? = null
    private var accel: Sensor? = null
    private var detector = StepDetector()
    private var counting = false
    private var resetting = false
    private var countedMs = 0L
    private var since = 0L
    private lateinit var big: TextView
    private lateinit var status: TextView
    private lateinit var startStop: Button

    override fun liveView(): View {
        detector.set(store().getInt("steps", 0))
        countedMs = store().getLong("ms", 0L)
        val box = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        big = text("0", 64f, brand, bold = true).apply { gravity = Gravity.CENTER_HORIZONTAL }
        box.addView(big, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        status = text("", 14f, muted).apply { gravity = Gravity.CENTER_HORIZONTAL }
        box.addView(status, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        startStop = Button(this).apply { setOnClickListener { setCounting(!counting) } }
        box.addView(startStop, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(8) })
        val row = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        row.addView(Button(this).apply { text = "Use counted steps"; setOnClickListener { useSteps() } }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        row.addView(Button(this).apply {
            text = "Clear"
            setOnClickListener { detector = StepDetector(); countedMs = 0; if (counting) since = SystemClock.elapsedRealtime(); show() }
        }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        box.addView(row)
        val sm = getSystemService(Context.SENSOR_SERVICE) as SensorManager
        accel = sm.getDefaultSensor(Sensor.TYPE_ACCELEROMETER)
        if (accel != null) sensors = sm
        show()
        return box
    }

    private fun minutesCounted(): Double =
        (countedMs + if (counting) SystemClock.elapsedRealtime() - since else 0L) / 60000.0

    private fun show() {
        big.text = "${detector.steps}"
        startStop.text = if (counting) "Stop counting" else "Start counting"
        status.text = when {
            accel == null -> "This phone has no accelerometer, so it cannot count steps. The calculator below still works."
            counting -> "Counting. Keep the phone in your hand or a front pocket; the screen stays on and the app must stay open."
            else -> "Counts only while this screen is open. ${String.format(Locale.US, "%.0f", minutesCounted())} min counted so far."
        }
    }

    private fun setCounting(on: Boolean) {
        if (on == counting) return
        if (on && accel == null) return
        counting = on
        if (on) {
            since = SystemClock.elapsedRealtime()
            window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
            sensors?.registerListener(this, accel, SensorManager.SENSOR_DELAY_GAME)
        } else {
            countedMs += SystemClock.elapsedRealtime() - since
            window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
            sensors?.unregisterListener(this)
        }
        show()
    }

    /** Puts the counted steps and minutes into the form below (which recomputes the result). */
    private fun useSteps() {
        val edits = ArrayList<EditText>()
        fun walk(v: View) { if (v is EditText) edits.add(v) else if (v is ViewGroup) for (k in 0 until v.childCount) walk(v.getChildAt(k)) }
        walk(window.decorView)
        val ids = spec.fields.filter { it.type != FieldType.SELECT && it.type != FieldType.CHECK }.map { it.id }
        edits.getOrNull(ids.indexOf("steps"))?.setText("${detector.steps}")
        val min = minutesCounted()
        if (min >= 1) edits.getOrNull(ids.indexOf("minutes"))?.setText(String.format(Locale.US, "%.0f", min))
    }

    override fun onReset() {
        resetting = true
        store().edit().clear().apply()
    }

    override fun onPause() {
        super.onPause()
        setCounting(false)
        if (!resetting) store().edit().putInt("steps", detector.steps).putLong("ms", countedMs).apply()
    }

    override fun onAccuracyChanged(sensor: Sensor?, accuracy: Int) {}

    override fun onSensorChanged(event: SensorEvent) {
        if (event.sensor.type != Sensor.TYPE_ACCELEROMETER) return
        val v = event.values
        if (detector.feed(SystemClock.elapsedRealtime(), v[0].toDouble(), v[1].toDouble(), v[2].toDouble())) big.text = "${detector.steps}"
    }
}
