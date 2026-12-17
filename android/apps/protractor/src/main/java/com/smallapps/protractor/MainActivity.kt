package com.smallapps.protractor

import android.content.Context
import android.hardware.Sensor
import android.hardware.SensorEvent
import android.hardware.SensorEventListener
import android.hardware.SensorManager
import android.view.Gravity
import android.view.View
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.view.ViewGroup.LayoutParams.WRAP_CONTENT
import android.widget.LinearLayout
import android.widget.TextView
import com.smallapps.common.Num
import com.smallapps.common.SpecActivity

class MainActivity : SpecActivity(), SensorEventListener {
    override val spec = buildSpec()

    private var sensors: SensorManager? = null
    private val acc = DoubleArray(3)
    private var hasAcc = false
    private lateinit var big: TextView
    private lateinit var edge: TextView
    private lateinit var dial: ProtractorView

    override fun liveView(): View {
        val box = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        big = text("", 30f, brand, bold = true).apply { gravity = Gravity.CENTER_HORIZONTAL }
        box.addView(big, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        box.addView(text("Lay a small object on the screen with its corner on the centre dot, then drag the two blue arms along its sides.", 13f, muted))
        dial = ProtractorView(this)
        dial.armA = store().getFloat("a", 0f).toDouble()
        dial.armB = store().getFloat("b", 60f).toDouble()
        dial.onChange = { showAngle() }
        box.addView(dial, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(8) })
        edge = text("", 14f, ink).apply { setPadding(0, dp(8), 0, 0) }
        box.addView(edge)
        val sm = getSystemService(Context.SENSOR_SERVICE) as SensorManager
        if (sm.getDefaultSensor(Sensor.TYPE_ACCELEROMETER) == null) edge.text = "No accelerometer: phone-edge mode is not available."
        else sensors = sm
        showAngle()
        return box
    }

    private fun showAngle() {
        val d = between(dial.armA, dial.armB)
        big.text = "${Num.fmt(d, 1)}°"
    }

    private var resetting = false

    override fun onReset() {
        resetting = true
        store().edit().clear().apply()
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
        if (!resetting) store().edit().putFloat("a", dial.armA.toFloat()).putFloat("b", dial.armB.toFloat()).apply()
    }

    override fun onAccuracyChanged(sensor: Sensor?, accuracy: Int) {}

    override fun onSensorChanged(event: SensorEvent) {
        if (event.sensor.type != Sensor.TYPE_ACCELEROMETER) return
        for (i in 0..2) {
            val v = event.values[i].toDouble()
            acc[i] = if (hasAcc) acc[i] + 0.1 * (v - acc[i]) else v
        }
        hasAcc = true
        val a = edgeAngle(acc[0], acc[1], acc[2])
        edge.text = if (a == null) "Phone edge mode: stand the phone up and lay its long side on a slope to read its angle."
        else "Phone edge mode: long side is ${Num.fmt(a, 1)}° from level (${Num.fmt(90 - a, 1)}° from upright)."
    }
}
