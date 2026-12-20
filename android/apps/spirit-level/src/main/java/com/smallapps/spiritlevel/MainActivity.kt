package com.smallapps.spiritlevel

import android.content.Context
import android.hardware.Sensor
import android.hardware.SensorEvent
import android.hardware.SensorEventListener
import android.hardware.SensorManager
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.view.ViewGroup.LayoutParams.WRAP_CONTENT
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.Spinner
import android.widget.TextView
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.SpecActivity

class MainActivity : SpecActivity(), SensorEventListener {
    override val spec = buildSpec()

    private var sensors: SensorManager? = null
    private val acc = DoubleArray(3)
    private var hasAcc = false
    private var current: Tilt? = null
    private var firstHalf: Tilt? = null
    private lateinit var big: TextView
    private lateinit var small: TextView
    private lateinit var vial: LevelView
    private lateinit var calib: Button

    override fun liveView(): View {
        val box = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        big = text("—", 26f, brand, bold = true).apply { gravity = Gravity.CENTER_HORIZONTAL }
        box.addView(big, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        vial = LevelView(this)
        box.addView(vial, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(8) })
        small = text("Lay the phone on the surface, or stand it on an edge.", 14f, muted).apply { setPadding(0, dp(8), 0, 0) }
        box.addView(small)
        calib = Button(this).apply { text = "Calibrate"; setOnClickListener { calibrateStep() } }
        box.addView(calib, LinearLayout.LayoutParams(WRAP_CONTENT, WRAP_CONTENT).apply { topMargin = dp(6) })
        box.addView(Button(this).apply { text = "Copy tilt to the slope box"; setOnClickListener { copyTilt() } },
            LinearLayout.LayoutParams(WRAP_CONTENT, WRAP_CONTENT))
        val sm = getSystemService(Context.SENSOR_SERVICE) as SensorManager
        if (sm.getDefaultSensor(Sensor.TYPE_ACCELEROMETER) == null) small.text = "This phone has no accelerometer. The slope calculator below still works."
        else sensors = sm
        return box
    }

    private fun offset(key: String) = store().getFloat(key, 0f).toDouble()

    /** Two-step calibration: a reading, then one after turning the phone 180° on the same spot. */
    private fun calibrateStep() {
        val t = current ?: return
        val a = firstHalf
        if (a == null) {
            firstHalf = rawOf(t)
            calib.text = "Now turn it 180° on the same spot and tap"
            return
        }
        val b = rawOf(t)
        store().edit()
            .putFloat("ox", calibrate(a.x, b.x).toFloat())
            .putFloat("oy", calibrate(a.y, b.y).toFloat())
            .putFloat("oe", calibrate(a.edge, b.edge).toFloat())
            .apply()
        firstHalf = null
        calib.text = "Calibrated. Tap to calibrate again"
    }

    /** The reading without the saved calibration (current holds calibrated values). */
    private fun rawOf(t: Tilt) = t.copy(x = t.x + offset("ox"), y = t.y + offset("oy"), edge = t.edge + offset("oe"))

    override fun onReset() {
        store().edit().clear().apply()
    }

    private fun copyTilt() {
        val t = current ?: return
        val deg = if (t.flat) Math.max(Math.abs(t.x), Math.abs(t.y)) else Math.abs(t.edge)
        val edits = ArrayList<EditText>()
        val spinners = ArrayList<Spinner>()
        fun walk(v: View) {
            when (v) {
                is EditText -> edits.add(v)
                is Spinner -> spinners.add(v)
                is ViewGroup -> for (i in 0 until v.childCount) walk(v.getChildAt(i))
            }
        }
        walk(window.decorView)
        val textIds = spec.fields.filter { it.type != FieldType.SELECT && it.type != FieldType.CHECK }.map { it.id }
        val selectIds = spec.fields.filter { it.type == FieldType.SELECT }.map { it.id }
        spinners.getOrNull(selectIds.indexOf("unit"))?.setSelection(0)
        edits.getOrNull(textIds.indexOf("value"))?.setText(String.format(java.util.Locale.US, "%.2f", deg))
    }

    override fun onResume() {
        super.onResume()
        val sm = sensors ?: return
        hasAcc = false
        sm.registerListener(this, sm.getDefaultSensor(Sensor.TYPE_ACCELEROMETER), SensorManager.SENSOR_DELAY_UI)
    }

    override fun onPause() {
        super.onPause()
        sensors?.unregisterListener(this)
    }

    override fun onAccuracyChanged(sensor: Sensor?, accuracy: Int) {}

    override fun onSensorChanged(event: SensorEvent) {
        if (event.sensor.type != Sensor.TYPE_ACCELEROMETER) return
        for (i in 0..2) {
            val v = event.values[i].toDouble()
            acc[i] = if (hasAcc) acc[i] + 0.1 * (v - acc[i]) else v
        }
        hasAcc = true
        val raw = tilt(acc[0], acc[1], acc[2])
        if (raw == null) { big.text = "Hold still"; vial.ready = false; vial.invalidate(); return }
        val t = raw.copy(x = raw.x - offset("ox"), y = raw.y - offset("oy"), edge = raw.edge - offset("oe"))
        current = t
        vial.flat = t.flat
        vial.xDeg = t.x; vial.yDeg = t.y; vial.edgeDeg = t.edge
        vial.ready = true
        if (t.flat) {
            vial.level = Math.abs(t.x) <= 0.3 && Math.abs(t.y) <= 0.3
            big.text = verdict(t.x, t.y, 0.3)
            small.text = "Left-right ${Num.fmt(t.x, 1)}°, front-back ${Num.fmt(t.y, 1)}°. Level means within 0.3°."
        } else {
            vial.level = Math.abs(t.edge) <= 0.3
            big.text = edgeVerdict(t.edge, 0.3)
            small.text = "Standing on an edge: ${Num.fmt(Math.abs(t.edge), 1)}° from level. Level means within 0.3°."
        }
        vial.invalidate()
    }
}
