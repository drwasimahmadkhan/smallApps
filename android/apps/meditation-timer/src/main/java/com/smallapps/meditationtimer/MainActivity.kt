package com.smallapps.meditationtimer

import android.media.AudioManager
import android.media.ToneGenerator
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import android.view.Gravity
import android.view.View
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.view.ViewGroup.LayoutParams.WRAP_CONTENT
import android.view.WindowManager
import android.widget.Button
import android.widget.LinearLayout
import android.widget.TextView
import com.smallapps.common.AppSpec
import com.smallapps.common.InputError
import com.smallapps.common.SpecActivity
import java.time.LocalDate

class MainActivity : SpecActivity() {
    /** The form's latest values, so the timer uses the minutes typed below. */
    private var form: Map<String, String> = emptyMap()

    override val spec: AppSpec = buildSpec { store().getString("log", "") ?: "" }.let { s ->
        AppSpec(s.title, s.tagline, s.fields) { v -> form = v; s.compute(v).also { if (!active && ::timeView.isInitialized) show() } }
    }

    private var active = false // a sit has been started and not finished or stopped
    private var running = false
    private var startAt = 0L // elapsedRealtime of Start, moved on by any pauses
    private var pausedMs = 0L
    private var lastSec = -1
    private var current = Sit(15, 1200, 300, 3)
    private var tone: ToneGenerator? = null
    private val handler = Handler(Looper.getMainLooper())
    private val ticker = object : Runnable {
        override fun run() {
            if (!running) return
            tick()
            if (running) handler.postDelayed(this, 200)
        }
    }
    private lateinit var partView: TextView
    private lateinit var timeView: TextView
    private lateinit var nextView: TextView
    private lateinit var startBtn: Button

    private fun settings(): Sit = try {
        sit(form.ifEmpty { spec.defaults() })
    } catch (e: InputError) {
        Sit(15, 1200, 300, 3)
    }

    override fun liveView(): View {
        val s = store()
        active = s.getBoolean("active", false)
        running = s.getBoolean("running", false)
        startAt = s.getLong("startAt", 0L)
        pausedMs = s.getLong("pausedMs", 0L)
        lastSec = s.getInt("lastSec", -1)
        current = Sit(s.getInt("prep", 15), s.getInt("sitSec", 1200), s.getInt("intervalSec", 300), s.getInt("strikes", 3))
        val box = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        partView = text("", 16f, ink, bold = true).apply { gravity = Gravity.CENTER }
        box.addView(partView, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        timeView = text("", 56f, brand, bold = true).apply { gravity = Gravity.CENTER }
        box.addView(timeView, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        nextView = text("", 13f, muted).apply { gravity = Gravity.CENTER }
        box.addView(nextView, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        val row = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        startBtn = Button(this).apply { minWidth = 0; minimumWidth = 0; minHeight = dp(56); setOnClickListener { if (running) pause() else start() } }
        row.addView(startBtn, LinearLayout.LayoutParams(0, WRAP_CONTENT, 2f))
        row.addView(Button(this).apply { text = "Stop"; minWidth = 0; minimumWidth = 0; minHeight = dp(56); setOnClickListener { stop() } },
            LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        box.addView(row, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(8) })
        show()
        return box
    }

    private fun elapsedSec(): Int = ((if (running) SystemClock.elapsedRealtime() - startAt else pausedMs) / 1000).toInt()

    private fun start() {
        if (!active) {
            current = settings()
            pausedMs = 0L
            lastSec = -1
            active = true
        }
        startAt = SystemClock.elapsedRealtime() - pausedMs
        running = true
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        handler.removeCallbacks(ticker)
        handler.post(ticker)
        show()
    }

    private fun pause() {
        if (running) pausedMs = SystemClock.elapsedRealtime() - startAt
        running = false
        handler.removeCallbacks(ticker)
        window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        show()
    }

    private fun tick() {
        val sec = elapsedSec()
        val all = bells(current)
        due(all, lastSec, sec).forEach { ring(it) }
        lastSec = sec
        if (sec >= current.prepSec + current.sitSec) {
            save(current.sitSec / 60)
            pause()
            active = false
            partView.text = "Done · ${current.sitSec / 60} minutes saved"
            return
        }
        show()
    }

    /** Stop early: a sit of a minute or more is still saved, in whole minutes. */
    private fun stop() {
        if (active) save(minutesSat(current, elapsedSec()))
        pause()
        active = false
        pausedMs = 0L
        show()
    }

    private fun save(minutes: Int) {
        if (minutes < 1) return
        val line = "${LocalDate.now()}, $minutes"
        val old = (store().getString("log", "") ?: "").lines().filter { it.isNotBlank() }
        store().edit().putString("log", (old + line).takeLast(3000).joinToString("\n")).apply()
        refreshResult()
    }

    private fun ring(b: Bell) {
        val strikes = if (b.kind == BellKind.END) current.strikes else 1
        for (i in 0 until strikes) handler.postDelayed({ tone?.startTone(ToneGenerator.TONE_PROP_BEEP, 350) }, i * 1500L)
    }

    private fun show() {
        val s = if (active) current else settings()
        val sec = if (active) elapsedSec() else 0
        val (part, left) = partAt(s, sec)
        timeView.text = clock(if (active) left else s.sitSec)
        partView.text = when {
            !active -> "Ready: ${s.sitSec / 60} minutes after ${s.prepSec} s to settle in"
            running -> part
            else -> "$part (paused)"
        }
        val next = bells(s).firstOrNull { it.atSec > sec }
        nextView.text = if (next == null || !active) "Bells are soft beeps at media volume." else "Next bell in ${clock(next.atSec - sec)}"
        startBtn.text = when { running -> "Pause"; active -> "Resume"; else -> "Start" }
    }

    override fun onResume() {
        super.onResume()
        tone = try { ToneGenerator(AudioManager.STREAM_MUSIC, 70) } catch (e: RuntimeException) { null }
        if (running) {
            window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
            handler.removeCallbacks(ticker)
            handler.post(ticker)
        }
    }

    override fun onPause() {
        super.onPause()
        // Turning the phone keeps the sit going; leaving the app pauses it, as nothing runs in the background.
        if (!isChangingConfigurations) pause()
        handler.removeCallbacksAndMessages(null)
        tone?.release(); tone = null
        store().edit().putBoolean("active", active).putBoolean("running", running).putLong("startAt", startAt)
            .putLong("pausedMs", pausedMs).putInt("lastSec", lastSec).putInt("prep", current.prepSec)
            .putInt("sitSec", current.sitSec).putInt("intervalSec", current.intervalSec).putInt("strikes", current.strikes).apply()
    }

    override fun onReset() {
        handler.removeCallbacksAndMessages(null)
        active = false; running = false; pausedMs = 0L; lastSec = -1
        window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        store().edit().clear().apply()
    }
}
