package com.smallapps.hadithoftheday

import android.content.Intent
import android.os.Handler
import android.os.Looper
import android.view.Gravity
import android.view.View
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.view.ViewGroup.LayoutParams.WRAP_CONTENT
import android.widget.Button
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast
import com.smallapps.common.Dates
import com.smallapps.common.InputError
import com.smallapps.common.SpecActivity

/** The day's hadith in large type above the form, with previous / today / next day, a favourite star and Share. */
class MainActivity : SpecActivity() {
    override val spec = buildSpec()

    private val ticker = Handler(Looper.getMainLooper())
    private var lastValues = ""
    private var current: Hadith? = null
    private lateinit var head: TextView
    private lateinit var arabic: TextView
    private lateinit var body: TextView
    private lateinit var source: TextView
    private lateinit var star: Button

    // Watches the form so the card follows a typed date or favourites.
    private val watch = object : Runnable {
        override fun run() {
            if (currentValues().toString() != lastValues) show()
            ticker.postDelayed(this, 400)
        }
    }

    override fun liveView(): View {
        val box = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        head = text("", 13f, muted, bold = true)
        arabic = text("", 22f, ink).apply { gravity = Gravity.RIGHT; setLineSpacing(0f, 1.3f); setPadding(0, dp(8), 0, 0) }
        body = text("", 17f, ink).apply { setPadding(0, dp(8), 0, 0); setLineSpacing(0f, 1.15f); setTextIsSelectable(true) }
        source = text("", 13f, brand, bold = true).apply { setPadding(0, dp(8), 0, 0) }
        listOf(head, arabic, body, source).forEach { box.addView(it, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT)) }
        val row1 = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL; setPadding(0, dp(8), 0, 0) }
        row1.addView(compactButton("◀ Day") { move(-1) }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        row1.addView(compactButton("Today") { setField("date", Dates.today()) }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        row1.addView(compactButton("Day ▶") { move(1) }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        val row2 = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        star = compactButton("☆ Favourite") { toggleStar() }
        row2.addView(star, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        row2.addView(compactButton("Share") { share() }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        box.addView(row1, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        box.addView(row2, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        show()
        return box
    }

    override fun onResume() { super.onResume(); ticker.post(watch) }
    override fun onPause() { ticker.removeCallbacks(watch); super.onPause() }

    private fun date() = Dates.parse(currentValues()["date"], "the date")

    private fun show() {
        val v = currentValues()
        lastValues = v.toString()
        val d = try { date() } catch (e: InputError) {
            current = null
            head.text = e.message
            arabic.text = ""; body.text = ""; source.text = ""
            arabic.visibility = View.GONE
            return
        }
        val h = hadithFor(d)
        current = h
        val favs = try { parseFavourites(v["favs"]) } catch (e: InputError) { emptySet<Int>() }
        head.text = Dates.long(d) + " · " + h.topic
        arabic.text = h.arabic
        arabic.visibility = if (h.arabic.isEmpty()) View.GONE else View.VISIBLE
        body.text = h.text
        source.text = "Narrated by ${h.narrator}\n${h.ref}"
        star.text = if (h.no in favs) "★ Favourite" else "☆ Favourite"
    }

    private fun move(days: Long) {
        val d = try { date() } catch (e: InputError) { return }
        setField("date", d.plusDays(days).toString())
        show()
    }

    private fun toggleStar() {
        val h = current ?: return
        try {
            setField("favs", toggleFavourite(currentValues()["favs"], h.no))
        } catch (e: InputError) {
            Toast.makeText(this, e.message, Toast.LENGTH_LONG).show()
            return
        }
        show()
    }

    private fun share() {
        val d = try { date() } catch (e: InputError) { return }
        val send = Intent(Intent.ACTION_SEND).apply {
            type = "text/plain"
            putExtra(Intent.EXTRA_TEXT, shareText(d))
        }
        try {
            startActivity(Intent.createChooser(send, "Share hadith"))
        } catch (e: Exception) {
            Toast.makeText(this, "No app to share with. Use Copy result below.", Toast.LENGTH_LONG).show()
        }
    }
}
