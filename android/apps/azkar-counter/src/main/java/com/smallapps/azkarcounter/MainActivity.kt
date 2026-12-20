package com.smallapps.azkarcounter

import android.view.Gravity
import android.view.KeyEvent
import android.view.View
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.view.ViewGroup.LayoutParams.WRAP_CONTENT
import android.widget.Button
import android.widget.CheckBox
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast
import com.smallapps.common.SpecActivity
import java.time.LocalDate
import java.time.LocalTime

class MainActivity : SpecActivity() {
    override val spec = buildSpec { store().getString("done", "") ?: "" }

    private var set = AzkarSet.MORNING
    private var place = Place(0, 0)
    private var volumeKeys = false
    private lateinit var morningBtn: Button
    private lateinit var eveningBtn: Button
    private lateinit var progressView: TextView
    private lateinit var nameView: TextView
    private lateinit var wordsView: TextView
    private lateinit var countView: TextView

    private fun key(s: AzkarSet) = if (s == AzkarSet.MORNING) "m" else "e"

    override fun liveView(): View {
        val s = store()
        val today = LocalDate.now().toString()
        if (s.getString("day", "") != today) {
            // A new day starts both lists again.
            s.edit().putString("day", today).remove("m_i").remove("m_c").remove("e_i").remove("e_c").apply()
        }
        set = defaultSet(LocalTime.now().hour)
        volumeKeys = s.getBoolean("volume", false)
        place = load(set)
        val box = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        val choose = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        morningBtn = Button(this).apply { text = "Morning"; setOnClickListener { switchTo(AzkarSet.MORNING) } }
        eveningBtn = Button(this).apply { text = "Evening"; setOnClickListener { switchTo(AzkarSet.EVENING) } }
        choose.addView(morningBtn, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        choose.addView(eveningBtn, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        box.addView(choose)
        progressView = text("", 13f, muted).apply { setPadding(0, dp(8), 0, 0) }
        box.addView(progressView)
        nameView = text("", 18f, ink, bold = true).apply { setPadding(0, dp(4), 0, 0) }
        box.addView(nameView)
        wordsView = text("", 16f, ink).apply { setPadding(0, dp(4), 0, 0) }
        box.addView(wordsView)
        countView = text("", 40f, brand, bold = true).apply { gravity = Gravity.CENTER }
        box.addView(countView, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(8) })
        box.addView(Button(this).apply {
            text = "Tap"
            textSize = 32f
            setOnClickListener { tapOnce() }
        }, LinearLayout.LayoutParams(MATCH_PARENT, dp(110)).apply { topMargin = dp(6) })
        val row = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        fun small(label: String, click: () -> Unit) = Button(this).apply {
            text = label
            minWidth = 0; minimumWidth = 0 // three buttons must fit a narrow phone
            setOnClickListener { click() }
            row.addView(this, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        }
        small("Undo") { place = undo(place, azkar(set)); save(); show() }
        small("Skip") {
            val list = azkar(set)
            if (place.index < list.size) { place = Place(place.index + 1, 0); finishIfDone(list); save(); show() }
        }
        small("Restart") { Toast.makeText(this, "Hold Restart to start this list again", Toast.LENGTH_SHORT).show() }
            .setOnLongClickListener { place = Place(0, 0); save(); show(); true }
        box.addView(row, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        box.addView(CheckBox(this).apply {
            text = "Count with the volume-up key"
            isChecked = volumeKeys
            setOnCheckedChangeListener { _, c -> volumeKeys = c; store().edit().putBoolean("volume", c).apply() }
        })
        show()
        return box
    }

    private fun load(s: AzkarSet): Place {
        val p = store()
        val list = azkar(s)
        val i = p.getInt(key(s) + "_i", 0).coerceIn(0, list.size)
        val c = if (i < list.size) p.getInt(key(s) + "_c", 0).coerceIn(0, list[i].times - 1) else 0
        return Place(i, c)
    }

    private fun save() {
        store().edit().putInt(key(set) + "_i", place.index).putInt(key(set) + "_c", place.count).apply()
    }

    private fun switchTo(s: AzkarSet) {
        save()
        set = s
        place = load(s)
        show()
    }

    private fun tapOnce() {
        val list = azkar(set)
        if (place.index >= list.size) return
        place = advance(place, list)
        finishIfDone(list)
        save()
        show()
    }

    /** Records today's set once it is finished, so the streaks below include it. */
    private fun finishIfDone(list: List<Dhikr>) {
        if (place.index < list.size) return
        val line = LocalDate.now().toString() + ", " + set.label.lowercase()
        val old = (store().getString("done", "") ?: "").lines().filter { it.isNotBlank() }
        if (line !in old) {
            store().edit().putString("done", (old + line).takeLast(3000).joinToString("\n")).apply()
            refreshResult()
        }
    }

    private fun show() {
        val list = azkar(set)
        morningBtn.isEnabled = set != AzkarSet.MORNING
        eveningBtn.isEnabled = set != AzkarSet.EVENING
        if (place.index >= list.size) {
            progressView.text = "${set.label} adhkar: all ${list.size} done"
            nameView.text = "${set.label} adhkar complete for today"
            wordsView.text = "Saved in the log below. Hold Restart to read them again."
            countView.text = "✓"
            return
        }
        val d = list[place.index]
        progressView.text = "${set.label} · ${place.index + 1} of ${list.size} · ${left(place, list)} recitations to go"
        nameView.text = d.name
        wordsView.text = d.words
        countView.text = "${place.count} of ${d.times}"
    }

    override fun onKeyDown(keyCode: Int, event: KeyEvent?): Boolean {
        if (volumeKeys && keyCode == KeyEvent.KEYCODE_VOLUME_UP) { tapOnce(); return true }
        return super.onKeyDown(keyCode, event)
    }

    override fun onReset() {
        store().edit().clear().apply()
    }
}
