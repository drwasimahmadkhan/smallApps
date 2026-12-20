package com.smallapps.countertally

import android.os.Handler
import android.os.Looper
import android.view.Gravity
import android.view.KeyEvent
import android.view.View
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.view.ViewGroup.LayoutParams.WRAP_CONTENT
import android.widget.Button
import android.widget.CheckBox
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast
import com.smallapps.common.Num
import com.smallapps.common.SpecActivity
import java.util.Locale

class MainActivity : SpecActivity() {
    override val spec = buildSpec { store().getString("saved", "") ?: "" }

    private var count = 0
    private var firstTap = 0L
    private var volumeKeys = false
    private lateinit var countView: TextView
    private lateinit var paceView: TextView
    private lateinit var savedView: TextView
    private lateinit var nameBox: EditText
    private val handler = Handler(Looper.getMainLooper())
    private val ticker = object : Runnable {
        override fun run() { showPace(); handler.postDelayed(this, 1000) }
    }

    override fun liveView(): View {
        val s = store()
        count = s.getInt("count", 0)
        firstTap = s.getLong("first", 0L)
        volumeKeys = s.getBoolean("volume", false)
        val box = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        nameBox = EditText(this).apply {
            hint = "What are you counting? (for example Gate A)"
            setSingleLine(true)
            setText(s.getString("name", ""))
        }
        box.addView(nameBox, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        countView = text("", 52f, brand, bold = true).apply { gravity = Gravity.CENTER }
        box.addView(countView, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(8) })
        paceView = text("", 14f, muted).apply { gravity = Gravity.CENTER }
        box.addView(paceView, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        box.addView(Button(this).apply {
            text = "+1"
            textSize = 36f
            setOnClickListener { add(1) }
        }, LinearLayout.LayoutParams(MATCH_PARENT, dp(110)).apply { topMargin = dp(10) })
        val row = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        fun small(label: String, click: () -> Unit) = Button(this).apply {
            text = label
            minWidth = 0; minimumWidth = 0 // three buttons must fit a narrow phone
            setOnClickListener { click() }
            row.addView(this, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        }
        small("−1") { add(-1) }
        small("Save") { save() }
        small("Clear") { Toast.makeText(this, "Hold Clear to set the count back to 0", Toast.LENGTH_SHORT).show() }
            .setOnLongClickListener { count = 0; firstTap = 0L; showCount(); true }
        box.addView(row, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        box.addView(CheckBox(this).apply {
            text = "Count with the volume keys (up +1, down −1)"
            isChecked = volumeKeys
            setOnCheckedChangeListener { _, c -> volumeKeys = c }
        })
        savedView = text("", 13f, muted).apply {
            setPadding(0, dp(6), 0, 0)
            setOnLongClickListener {
                store().edit().remove("saved").apply()
                showSaved(); refreshResult(); true
            }
        }
        box.addView(savedView)
        showCount(); showSaved()
        return box
    }

    private fun add(delta: Int) {
        val before = count
        count = tap(count, delta)
        if (before == 0 && count > 0 && firstTap == 0L) firstTap = System.currentTimeMillis()
        if (count == 0) firstTap = 0L
        showCount()
    }

    private fun save() {
        if (count == 0) {
            Toast.makeText(this, "Nothing counted yet", Toast.LENGTH_SHORT).show(); return
        }
        val line = cleanName(nameBox.text.toString()) + ", " + count
        val old = (store().getString("saved", "") ?: "").lines().filter { it.isNotBlank() }
        store().edit().putString("saved", (old + line).takeLast(300).joinToString("\n")).apply()
        count = 0; firstTap = 0L
        showCount(); showSaved(); refreshResult()
        Toast.makeText(this, "Saved: $line", Toast.LENGTH_SHORT).show()
    }

    private fun showCount() {
        countView.text = Num.fmt(count.toDouble(), 0)
        showPace()
    }

    private fun showPace() {
        val p = perMinute(count, firstTap, System.currentTimeMillis())
        paceView.text = when {
            count == 0 -> "Tap +1 to count"
            p == null -> "Pace shows after 10 seconds"
            else -> String.format(Locale.US, "%.1f a minute since the first tap", p)
        }
    }

    private fun showSaved() {
        val n = (store().getString("saved", "") ?: "").lines().count { it.isNotBlank() }
        savedView.text = if (n == 0) "Save puts the count in the sheet below and starts again from 0."
        else "$n saved ${if (n == 1) "count is" else "counts are"} in the sheet below. Hold this line to delete them."
    }

    override fun onKeyDown(keyCode: Int, event: KeyEvent?): Boolean {
        if (volumeKeys && keyCode == KeyEvent.KEYCODE_VOLUME_UP) { add(1); return true }
        if (volumeKeys && keyCode == KeyEvent.KEYCODE_VOLUME_DOWN) { add(-1); return true }
        return super.onKeyDown(keyCode, event)
    }

    override fun onResume() {
        super.onResume()
        handler.post(ticker)
    }

    override fun onPause() {
        super.onPause()
        handler.removeCallbacks(ticker)
        store().edit().putInt("count", count).putLong("first", firstTap).putBoolean("volume", volumeKeys)
            .putString("name", nameBox.text.toString()).apply()
    }

    override fun onReset() {
        store().edit().clear().apply()
        count = 0; firstTap = 0L; volumeKeys = false
        nameBox.setText("")
    }
}
