package com.smallapps.flashlightwithsos

import android.graphics.Color
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import android.view.Gravity
import android.view.View
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.view.ViewGroup.LayoutParams.WRAP_CONTENT
import android.widget.Button
import android.widget.CheckBox
import android.widget.LinearLayout
import android.widget.TextView
import com.smallapps.common.AppSpec
import com.smallapps.common.InputError
import com.smallapps.common.SpecActivity
import com.smallapps.common.Torch

class MainActivity : SpecActivity() {
    private val base = buildSpec()
    private var current = LightSettings(250, 2.0, 50.0)

    // Same fields and results as buildSpec(); the live light uses the Morse unit and strobe typed below.
    override val spec = AppSpec(base.title, base.tagline, base.fields) { v ->
        try { current = lightSettings(v) } catch (e: InputError) { }
        base.compute(v)
    }

    private enum class Mode(val label: String) { TORCH("Torch"), STROBE("Strobe"), SOS("SOS") }

    private val ui = Handler(Looper.getMainLooper())
    private var torch: Torch? = null
    private var mode = Mode.TORCH
    private var running = false
    private var useScreen = false
    private var startAt = 0L
    private var pattern: List<Step>? = null
    private val player = object : Runnable {
        override fun run() {
            if (!running) return
            val p = pattern ?: return
            val pos = positionAt(p, SystemClock.elapsedRealtime() - startAt)
            light(pos.on)
            if (running) ui.postDelayed(this, maxOf(5L, pos.msLeft))
        }
    }

    private lateinit var status: TextView
    private lateinit var info: TextView
    private lateinit var power: Button
    private lateinit var screenBox: CheckBox
    private lateinit var panel: View
    private val modeButtons = HashMap<Mode, Button>()

    override fun liveView(): View {
        val t = Torch.open(this)
        torch = t
        mode = Mode.values().firstOrNull { it.name == store().getString("mode", null) } ?: Mode.TORCH
        useScreen = !t.available || store().getBoolean("screen", false)
        val box = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        status = text("", 28f, brand, bold = true).apply { gravity = Gravity.CENTER_HORIZONTAL }
        box.addView(status, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        power = Button(this).apply { textSize = 22f; minHeight = dp(80); setOnClickListener { if (running) stop() else start() } }
        box.addView(power, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(6) })
        val row = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        Mode.values().forEach { m ->
            val b = compactButton(m.label) { choose(m) }
            modeButtons[m] = b
            row.addView(b, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        }
        box.addView(row, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        screenBox = CheckBox(this).apply {
            text = "Use the screen as the light"
            isChecked = useScreen
            isEnabled = t.available
            setOnCheckedChangeListener { _, c -> switchSource(c) }
        }
        box.addView(screenBox)
        panel = View(this).apply { setBackgroundColor(Color.BLACK); setOnClickListener { if (running) stop() else start() } }
        box.addView(panel, LinearLayout.LayoutParams(MATCH_PARENT, dp(220)).apply { topMargin = dp(4) })
        info = text("", 13f, muted).apply { setPadding(0, dp(6), 0, 0) }
        box.addView(info)
        show()
        return box
    }

    private fun choose(m: Mode) {
        mode = m
        store().edit().putString("mode", m.name).apply()
        if (running) { stopLight(); start() } else show()
    }

    private fun switchSource(screen: Boolean) {
        val was = running
        if (was) stopLight()
        useScreen = screen
        store().edit().putBoolean("screen", screen).apply()
        if (was) start() else show()
    }

    private fun start() {
        if (!onScreen) return
        val s = current
        pattern = when (mode) {
            Mode.TORCH -> null
            Mode.STROBE -> strobePattern(s.perSecond, s.onPercent)
            Mode.SOS -> sosPattern(s.unitMs)
        }
        running = true
        keepScreenOn(true)
        if (useScreen) fullBrightness(true)
        startAt = SystemClock.elapsedRealtime()
        ui.removeCallbacks(player)
        if (pattern == null) light(true) else ui.post(player)
        show()
    }

    /** Switches the light (flash, or the white panel); if the flash fails, stops and says why. */
    private fun light(on: Boolean) {
        if (useScreen) { panel.setBackgroundColor(if (on) Color.WHITE else Color.BLACK); return }
        val t = torch ?: return
        if (!t.set(on) && on) {
            stopLight()
            show()
            info.text = (t.problem ?: Torch.NO_FLASH) + " You can tick \"Use the screen as the light\"."
        }
    }

    private fun stopLight() {
        running = false
        ui.removeCallbacks(player)
        torch?.let { if (it.isOn) it.set(false) }
        panel.setBackgroundColor(Color.BLACK)
        fullBrightness(false)
        keepScreenOn(false)
    }

    private fun stop() {
        stopLight()
        show()
    }

    private fun show() {
        status.text = if (!running) "Off" else when (mode) {
            Mode.TORCH -> "Light on"
            Mode.STROBE -> "Strobe on"
            Mode.SOS -> "Sending SOS"
        }
        status.setTextColor(if (running) brand else muted)
        power.text = if (running) "Turn off" else "Turn on"
        modeButtons.forEach { (m, b) -> b.text = if (m == mode) "● ${m.label}" else m.label }
        panel.visibility = if (useScreen) View.VISIBLE else View.GONE
        val s = current
        val lines = ArrayList<String>()
        if (torch?.available != true) lines += Torch.NO_FLASH + " The screen is used as the light, at full brightness."
        lines += when (mode) {
            Mode.TORCH -> "A steady light."
            Mode.STROBE -> "${com.smallapps.common.Num.fmtSmart(s.perSecond)} flashes a second (change it below)." +
                if (s.perSecond > 3) " Fast flashing can trigger seizures in people with photosensitive epilepsy." else ""
            Mode.SOS -> "· · · − − − · · · repeating, dot = ${s.unitMs} ms (change it below)."
        }
        if (useScreen) lines += "Tap the black panel to switch it on or off."
        info.text = lines.joinToString("\n")
    }

    override fun onPause() {
        super.onPause()
        // Nothing runs in the background: leaving the app switches the light off.
        stopLight()
        show()
    }

    override fun onReset() {
        stopLight()
        store().edit().clear().apply()
    }
}
