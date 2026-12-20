package com.smallapps.nightlight

import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.view.ViewGroup.LayoutParams.WRAP_CONTENT
import android.view.WindowManager
import android.widget.Button
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.TextView
import com.smallapps.common.AppSpec
import com.smallapps.common.InputError
import com.smallapps.common.SpecActivity

class MainActivity : SpecActivity() {
    /** The form's latest values, so the light uses the colour, brightness and minutes chosen below. */
    private var form: Map<String, String> = emptyMap()

    override val spec: AppSpec = buildSpec().let { s ->
        AppSpec(s.title, s.tagline, s.fields) { v -> form = v; s.compute(v).also { if (::swatch.isInitialized) showPreview() } }
    }

    private val handler = Handler(Looper.getMainLooper())
    private var overlay: FrameLayout? = null
    private var label: TextView? = null
    private var endAt = 0L
    private var current = Light("Warm white 2,700 K", Rgb(255, 167, 87), 20, 30)
    private val ticker = object : Runnable {
        override fun run() {
            val left = endAt - SystemClock.elapsedRealtime()
            if (left <= 0) { turnOff(); return }
            val min = (left + 59_999) / 60_000
            label?.text = "Tap anywhere to turn off · $min min left"
            handler.postDelayed(this, 1000)
        }
    }
    private lateinit var swatch: View
    private lateinit var info: TextView

    private fun chosen(): Light = try {
        light(form.ifEmpty { spec.defaults() })
    } catch (e: InputError) {
        Light("Warm white 2,700 K", Rgb(255, 167, 87), 20, 30)
    }

    override fun liveView(): View {
        val box = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        swatch = View(this)
        box.addView(swatch, LinearLayout.LayoutParams(MATCH_PARENT, dp(110)))
        info = text("", 13f, muted).apply { setPadding(0, dp(6), 0, 0) }
        box.addView(info)
        box.addView(Button(this).apply {
            text = "Turn on the light"
            textSize = 20f
            setOnClickListener { turnOn(SystemClock.elapsedRealtime() + chosen().minutes * 60_000L, chosen()) }
        }, LinearLayout.LayoutParams(MATCH_PARENT, dp(64)).apply { topMargin = dp(8) })
        showPreview()
        return box
    }

    private fun showPreview() {
        val l = chosen()
        swatch.background = rounded(l.rgb.argb())
        info.text = "${l.name} at ${l.brightness}% brightness, off after ${hm(l.minutes.toLong())}. Change them in the form below."
    }

    /** Fills the screen with the light until [until] (elapsedRealtime), with the screen kept on until then. */
    private fun turnOn(until: Long, l: Light) {
        if (overlay != null) turnOff()
        current = l
        endAt = until
        val dimText = Rgb(l.rgb.r * 55 / 100, l.rgb.g * 55 / 100, l.rgb.b * 55 / 100).argb()
        val words = TextView(this).apply {
            textSize = 14f
            setTextColor(dimText)
            gravity = Gravity.CENTER
            setPadding(dp(16), dp(16), dp(16), dp(24))
        }
        val frame = FrameLayout(this).apply {
            setBackgroundColor(l.rgb.argb())
            isClickable = true
            setOnClickListener { turnOff() }
            addView(words, FrameLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT, Gravity.BOTTOM))
        }
        addContentView(frame, ViewGroup.LayoutParams(MATCH_PARENT, MATCH_PARENT))
        overlay = frame
        label = words
        actionBar?.hide()
        window.addFlags(WindowManager.LayoutParams.FLAG_FULLSCREEN or WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        window.attributes = window.attributes.apply { screenBrightness = windowBrightness(l.brightness) }
        handler.removeCallbacks(ticker)
        handler.post(ticker)
    }

    private fun turnOff() {
        handler.removeCallbacks(ticker)
        overlay?.let { (it.parent as? ViewGroup)?.removeView(it) }
        overlay = null
        label = null
        endAt = 0L
        actionBar?.show()
        window.clearFlags(WindowManager.LayoutParams.FLAG_FULLSCREEN or WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        window.attributes = window.attributes.apply { screenBrightness = WindowManager.LayoutParams.BRIGHTNESS_OVERRIDE_NONE }
    }

    override fun onResume() {
        super.onResume()
        // Turning the phone rebuilds the screen; a light that was on comes back for the time it had left.
        val s = store()
        val until = s.getLong("endAt", 0L)
        if (until > SystemClock.elapsedRealtime() && overlay == null) {
            val l = Light(s.getString("name", "") ?: "", Rgb(s.getInt("r", 255), s.getInt("g", 167), s.getInt("b", 87)),
                s.getInt("pct", 20).coerceIn(1, 100), s.getInt("minutes", 30))
            handler.post { turnOn(until, l) }
        }
        s.edit().remove("endAt").apply()
    }

    override fun onPause() {
        super.onPause()
        val keep = isChangingConfigurations && overlay != null
        val e = store().edit()
        if (keep) {
            e.putLong("endAt", endAt).putString("name", current.name).putInt("r", current.rgb.r).putInt("g", current.rgb.g)
                .putInt("b", current.rgb.b).putInt("pct", current.brightness).putInt("minutes", current.minutes)
        } else e.remove("endAt")
        e.apply()
        // Leaving the app turns the light off: nothing runs in the background.
        turnOff()
    }

    @Deprecated("Back still closes the app when the light is off.")
    override fun onBackPressed() {
        if (overlay != null) turnOff() else super.onBackPressed()
    }

    override fun onReset() {
        turnOff()
        store().edit().clear().apply()
    }
}
