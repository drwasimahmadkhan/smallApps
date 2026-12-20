package com.smallapps.altimeter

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
import android.widget.TextView
import com.smallapps.common.AppSpec
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.SpecActivity
import java.util.Locale

class MainActivity : SpecActivity(), SensorEventListener {
    private val base = buildSpec()
    private var form: Reading? = null

    // Same fields and results as buildSpec(); the live reading also uses the sea-level and start pressures typed below.
    override val spec = AppSpec(base.title, base.tagline, base.fields) { v ->
        val r = try { reading(v) } catch (e: Exception) { form = null; throw e }
        form = r
        describe(r)
    }

    private var sensors: SensorManager? = null
    private var pressure: Double? = null
    private lateinit var big: TextView
    private lateinit var sub: TextView

    override fun liveView(): View {
        val box = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        big = text("—", 36f, brand, bold = true).apply { gravity = Gravity.CENTER_HORIZONTAL }
        box.addView(big, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        sub = text("", 14f, muted).apply { setPadding(0, dp(6), 0, 0) }
        box.addView(sub)
        val row = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        row.addView(Button(this).apply { text = "Use this reading"; setOnClickListener { copyTo("pressure") } },
            LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        row.addView(Button(this).apply { text = "Mark start"; setOnClickListener { copyTo("start") } },
            LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        box.addView(row)
        val sm = getSystemService(Context.SENSOR_SERVICE) as SensorManager
        if (sm.getDefaultSensor(Sensor.TYPE_PRESSURE) == null) {
            sub.text = "This phone has no barometer (pressure sensor), so there is no live reading. " +
                "Type a pressure from a weather report or another device below."
            row.visibility = View.GONE
        } else {
            sensors = sm
            sub.text = "Reading the pressure sensor…"
        }
        return box
    }

    /** Puts the live pressure into a text box of the form below (which recomputes the result). */
    private fun copyTo(id: String) {
        val p = pressure ?: return
        val edits = ArrayList<EditText>()
        fun walk(v: View) { if (v is EditText) edits.add(v) else if (v is ViewGroup) for (i in 0 until v.childCount) walk(v.getChildAt(i)) }
        walk(window.decorView)
        val ids = spec.fields.filter { it.type != FieldType.SELECT && it.type != FieldType.CHECK }.map { it.id }
        edits.getOrNull(ids.indexOf(id))?.setText(String.format(Locale.US, "%.2f", p))
    }

    override fun onResume() {
        super.onResume()
        val sm = sensors ?: return
        pressure = null
        sm.registerListener(this, sm.getDefaultSensor(Sensor.TYPE_PRESSURE), SensorManager.SENSOR_DELAY_NORMAL)
    }

    override fun onPause() {
        super.onPause()
        sensors?.unregisterListener(this)
    }

    override fun onAccuracyChanged(sensor: Sensor?, accuracy: Int) {}

    override fun onSensorChanged(event: SensorEvent) {
        if (event.sensor.type != Sensor.TYPE_PRESSURE) return
        val raw = event.values[0].toDouble()
        if (raw !in 300.0..1100.0) { sub.text = "The sensor gives ${Num.fmt(raw, 1)} hPa, which is out of range."; return }
        val p = pressure?.let { it + 0.1 * (raw - it) } ?: raw
        pressure = p
        val r = form
        val p0 = r?.p0 ?: STANDARD_HPA
        val h = altitude(p, p0)
        big.text = "${Num.fmt(h, 0)} m"
        val lines = ArrayList<String>()
        lines += "${Num.fmt(p, 1)} hPa now · ${Num.fmt(feet(h), 0)} ft · sea-level pressure ${Num.fmt(p0, 2)} hPa"
        r?.start?.let { s -> lines += "Since the start: ${Num.fmt(h - altitude(s, p0), 0)} m" }
        lines += "Water boils at ${Num.fmt(boilingC(p), 1)} °C here."
        sub.text = lines.joinToString("\n")
    }
}
