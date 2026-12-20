package com.smallapps.morseflashlight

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
import com.smallapps.common.SpecActivity
import com.smallapps.common.Torch

class MainActivity : SpecActivity() {
    private val base = buildSpec()

    /** The message typed below, or null while it has a mistake (the result card says what). */
    private var typed: Message? = null

    override val spec = AppSpec(base.title, base.tagline, base.fields) { v ->
        typed = try { message(v) } catch (e: Exception) { null }
        if (!running && ::send.isInitialized) show()
        base.compute(v)
    }

    private val ui = Handler(Looper.getMainLooper())
    private var torch: Torch? = null
    private var useScreen = false
    private var loop = false
    private var running = false
    private var startAt = 0L
    private var sending: Message? = null
    private var pattern: List<Step> = emptyList()
    private var letters: List<Char> = emptyList()
    private val player = object : Runnable {
        override fun run() {
            if (!running) return
            val m = sending ?: return
            val t = SystemClock.elapsedRealtime() - startAt
            val cycle = totalMs(pattern)
            // The last send ends after its final signal; the 7-unit pause after it is not waited for.
            if (!loop && t >= m.repeats * cycle - 7 * m.unitMs) { stop(); current.text = "Sent"; return }
            val pos = positionAt(pattern, t)
            light(pos.on)
            val step = pattern[pos.index]
            val c = letters[step.letter]
            current.text = "$c   ${MORSE.getValue(c).map { if (it == '.') "·" else "−" }.joinToString(" ")}"
            val round = t / cycle + 1
            progress.text = "Letter ${step.letter + 1} of ${letters.size}" +
                if (loop) " · send $round" else " · send $round of ${m.repeats}"
            if (running) ui.postDelayed(this, maxOf(5L, pos.msLeft))
        }
    }

    private lateinit var current: TextView
    private lateinit var progress: TextView
    private lateinit var info: TextView
    private lateinit var send: Button
    private lateinit var panel: View

    override fun liveView(): View {
        val t = Torch.open(this)
        torch = t
        useScreen = !t.available || store().getBoolean("screen", false)
        loop = store().getBoolean("loop", false)
        val box = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        current = text("Ready", 30f, brand, bold = true).apply { gravity = Gravity.CENTER_HORIZONTAL }
        box.addView(current, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        progress = text("", 14f, muted).apply { gravity = Gravity.CENTER_HORIZONTAL }
        box.addView(progress, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        send = Button(this).apply { textSize = 22f; minHeight = dp(72); setOnClickListener { if (running) { stop(); current.text = "Stopped" } else start() } }
        box.addView(send, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(6) })
        box.addView(CheckBox(this).apply {
            text = "Repeat until I stop it"
            isChecked = loop
            setOnCheckedChangeListener { _, c -> loop = c; store().edit().putBoolean("loop", c).apply() }
        })
        box.addView(CheckBox(this).apply {
            text = "Use the screen as the light"
            isChecked = useScreen
            isEnabled = t.available
            setOnCheckedChangeListener { _, c ->
                if (running) stop()
                useScreen = c
                store().edit().putBoolean("screen", c).apply()
                show()
            }
        })
        panel = View(this).apply { setBackgroundColor(Color.BLACK) }
        box.addView(panel, LinearLayout.LayoutParams(MATCH_PARENT, dp(200)).apply { topMargin = dp(4) })
        info = text("", 13f, muted).apply { setPadding(0, dp(6), 0, 0) }
        box.addView(info)
        show()
        return box
    }

    private fun start() {
        if (!onScreen) return
        val m = typed ?: run { info.text = "Fix the message below first: the result card says what is wrong."; return }
        sending = m
        pattern = timeline(m.words, m.unitMs)
        letters = m.words.flatMap { it.toList() }
        running = true
        keepScreenOn(true)
        if (useScreen) fullBrightness(true)
        startAt = SystemClock.elapsedRealtime()
        ui.removeCallbacks(player)
        ui.post(player)
        show()
    }

    /** Switches the light (flash, or the white panel); if the flash fails, stops and says why. */
    private fun light(on: Boolean) {
        if (useScreen) { panel.setBackgroundColor(if (on) Color.WHITE else Color.BLACK); return }
        val t = torch ?: return
        if (!t.set(on) && on) {
            stop()
            info.text = (t.problem ?: Torch.NO_FLASH) + " You can tick \"Use the screen as the light\"."
        }
    }

    private fun stop() {
        running = false
        ui.removeCallbacks(player)
        torch?.let { if (it.isOn) it.set(false) }
        panel.setBackgroundColor(Color.BLACK)
        fullBrightness(false)
        keepScreenOn(false)
        show()
    }

    private fun show() {
        send.text = if (running) "Stop" else "Send"
        panel.visibility = if (useScreen) View.VISIBLE else View.GONE
        if (!running) progress.text = typed?.let { "${it.words.joinToString(" ")} · dot ${it.unitMs} ms" } ?: ""
        val lines = ArrayList<String>()
        if (torch?.available != true) lines += Torch.NO_FLASH + " The screen is used as the light, at full brightness."
        lines += "Point the light at the person reading, and hold the phone steady."
        info.text = lines.joinToString("\n")
    }

    override fun onPause() {
        super.onPause()
        // Nothing runs in the background: leaving the app stops sending and switches the light off.
        if (running) { stop(); current.text = "Stopped" }
    }

    override fun onReset() {
        running = false
        ui.removeCallbacksAndMessages(null)
        torch?.let { if (it.isOn) it.set(false) }
        fullBrightness(false)
        keepScreenOn(false)
        store().edit().clear().apply()
    }
}
