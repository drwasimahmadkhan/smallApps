package com.smallapps.compass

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
import com.smallapps.common.AppSpec
import com.smallapps.common.SpecActivity

class MainActivity : SpecActivity(), SensorEventListener {
    private val base = buildSpec()
    private var plan: Plan? = null

    // Same fields and results as buildSpec(); the live compass also uses the declination and target typed below.
    override val spec = AppSpec(base.title, base.tagline, base.fields) { v ->
        val p = try { plan(v) } catch (e: Exception) { plan = null; throw e }
        plan = p
        describe(p)
    }

    private var sensors: SensorManager? = null
    private val grav = DoubleArray(3)
    private val mag = DoubleArray(3)
    private var hasGrav = false
    private var hasMag = false
    private var shown: Double? = null
    private lateinit var big: TextView
    private lateinit var sub: TextView
    private lateinit var dial: CompassView

    override fun liveView(): View {
        val box = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        big = text("—", 40f, brand, bold = true).apply { gravity = Gravity.CENTER_HORIZONTAL }
        box.addView(big, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        dial = CompassView(this)
        box.addView(dial, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(6) })
        sub = text("Hold the phone flat, away from metal and magnets.", 14f, muted).apply { setPadding(0, dp(8), 0, 0) }
        box.addView(sub)
        val sm = getSystemService(Context.SENSOR_SERVICE) as SensorManager
        if (sm.getDefaultSensor(Sensor.TYPE_MAGNETIC_FIELD) == null || sm.getDefaultSensor(Sensor.TYPE_ACCELEROMETER) == null) {
            sub.text = "This phone has no compass sensor. The calculator below still works."
        } else sensors = sm
        return box
    }

    override fun onResume() {
        super.onResume()
        val sm = sensors ?: return
        hasGrav = false; hasMag = false; shown = null
        sm.registerListener(this, sm.getDefaultSensor(Sensor.TYPE_ACCELEROMETER), SensorManager.SENSOR_DELAY_UI)
        sm.registerListener(this, sm.getDefaultSensor(Sensor.TYPE_MAGNETIC_FIELD), SensorManager.SENSOR_DELAY_UI)
    }

    override fun onPause() {
        super.onPause()
        sensors?.unregisterListener(this)
    }

    override fun onAccuracyChanged(sensor: Sensor?, accuracy: Int) {}

    override fun onSensorChanged(event: SensorEvent) {
        val target = when (event.sensor.type) {
            Sensor.TYPE_ACCELEROMETER -> grav.also { if (!hasGrav) { fill(it, event.values); hasGrav = true } }
            Sensor.TYPE_MAGNETIC_FIELD -> mag.also { if (!hasMag) { fill(it, event.values); hasMag = true } }
            else -> return
        }
        for (i in 0..2) target[i] += 0.2 * (event.values[i] - target[i])
        if (!hasGrav || !hasMag) return
        val phone = heading(grav, mag)
        if (phone == null) { sub.text = "Hold the phone flat and still."; return }
        @Suppress("DEPRECATION")
        val rotation = windowManager.defaultDisplay.rotation
        val h = smooth(shown, screenHeading(phone, rotation), 0.25)
        shown = h
        val p = plan
        val decl = p?.declination ?: 0.0
        val trueH = norm360(h + decl)
        big.text = "${Math.round(trueH) % 360}° ${point16(trueH)}"
        dial.headingTrue = trueH
        dial.target = p?.targetTrue
        val lines = ArrayList<String>()
        lines += if (decl == 0.0) "Magnetic heading (declination 0°)." else "True heading (magnetic ${Math.round(h) % 360}° + declination ${com.smallapps.common.Num.fmtSmart(decl)}°)."
        p?.targetTrue?.let { lines += "Target at ${Math.round(it) % 360}° (blue mark): ${turnHint(trueH, it)}." }
        val f = fieldStrength(mag)
        if (fieldDisturbed(f)) lines += "Magnetic field ${Math.round(f)} µT is not Earth's (about 25 to 65): move away from metal or magnets."
        sub.text = lines.joinToString("\n")
    }

    private fun fill(d: DoubleArray, v: FloatArray) { for (i in 0..2) d[i] = v[i].toDouble() }
}
