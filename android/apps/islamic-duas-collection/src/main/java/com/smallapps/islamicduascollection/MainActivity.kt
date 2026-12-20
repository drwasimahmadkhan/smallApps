package com.smallapps.islamicduascollection

import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.os.Handler
import android.os.Looper
import android.view.Gravity
import android.view.View
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.view.ViewGroup.LayoutParams.WRAP_CONTENT
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast
import com.smallapps.common.InputError
import com.smallapps.common.SpecActivity

/** A reader above the form: one dua at a time from the list the form selects, with star and copy. */
class MainActivity : SpecActivity() {
    override val spec = buildSpec()

    private val ticker = Handler(Looper.getMainLooper())
    private var lastValues = ""
    private var list: List<Dua> = emptyList()
    private var current: Dua? = null
    private lateinit var head: TextView
    private lateinit var arabic: TextView
    private lateinit var translit: TextView
    private lateinit var meaning: TextView
    private lateinit var source: TextView
    private lateinit var star: android.widget.Button

    // Watches the form (search, occasion, favourites) so the reader follows it.
    private val watch = object : Runnable {
        override fun run() {
            if (currentValues().toString() != lastValues) show()
            ticker.postDelayed(this, 400)
        }
    }

    override fun liveView(): View {
        val box = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        head = text("", 13f, muted, bold = true)
        arabic = text("", 26f, ink).apply { gravity = Gravity.RIGHT; setLineSpacing(0f, 1.35f); setTextIsSelectable(true) }
        translit = text("", 15f, muted).apply { setPadding(0, dp(8), 0, 0) }
        meaning = text("", 16f, ink).apply { setPadding(0, dp(8), 0, 0) }
        source = text("", 13f, brand, bold = true).apply { setPadding(0, dp(8), 0, 0) }
        listOf(head, arabic, translit, meaning, source).forEach { box.addView(it, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT)) }
        val row1 = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL; setPadding(0, dp(8), 0, 0) }
        row1.addView(compactButton("◀ Previous") { step(-1) }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        row1.addView(compactButton("Next ▶") { step(1) }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        val row2 = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        star = compactButton("☆ Favourite") { toggleStar() }
        row2.addView(star, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        row2.addView(compactButton("Copy dua") { copy() }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        box.addView(row1, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        box.addView(row2, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        show()
        return box
    }

    override fun onResume() { super.onResume(); ticker.post(watch) }
    override fun onPause() { ticker.removeCallbacks(watch); super.onPause() }
    override fun onReset() { store().edit().clear().apply() }

    private fun show() {
        val v = currentValues()
        lastValues = v.toString()
        list = try { shown(v) } catch (e: InputError) { blank(e.message ?: "Please check the form below."); return }
        if (list.isEmpty()) { blank("No dua matches the search below."); return }
        val saved = store().getInt("at", 1)
        val d = list.firstOrNull { it.no == saved } ?: list[0]
        current = d
        val favs = try { parseFavourites(v["favs"]) } catch (e: InputError) { emptySet<Int>() }
        head.text = "${list.indexOf(d) + 1} of ${list.size} · ${d.occasion}"
        arabic.text = d.arabic
        translit.text = d.translit
        meaning.text = d.meaning + if (d.note.isNotEmpty()) "\n\n" + d.note else ""
        source.text = "${d.no}. ${d.title} — ${d.ref}"
        star.text = if (d.no in favs) "★ Favourite" else "☆ Favourite"
    }

    private fun blank(message: String) {
        current = null
        head.text = message
        listOf(arabic, translit, meaning, source).forEach { it.text = "" }
        star.text = "☆ Favourite"
    }

    private fun step(by: Int) {
        val d = current ?: return
        val i = Math.floorMod(list.indexOf(d) + by, list.size)
        store().edit().putInt("at", list[i].no).apply()
        show()
    }

    private fun toggleStar() {
        val d = current ?: return
        try {
            setField("favs", toggleFavourite(currentValues()["favs"], d.no))
        } catch (e: InputError) {
            Toast.makeText(this, e.message, Toast.LENGTH_LONG).show()
            return
        }
        show()
    }

    private fun copy() {
        val d = current ?: return
        val cm = getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
        cm.setPrimaryClip(ClipData.newPlainText(d.title, copyText(d)))
        Toast.makeText(this, "Dua copied", Toast.LENGTH_SHORT).show()
    }
}
