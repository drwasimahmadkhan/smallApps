package com.smallapps.ruler

import android.view.View
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.view.ViewGroup.LayoutParams.WRAP_CONTENT
import android.widget.Button
import android.widget.LinearLayout
import android.widget.TextView
import com.smallapps.common.Num
import com.smallapps.common.SpecActivity

class MainActivity : SpecActivity() {
    override val spec = buildSpec()

    private lateinit var ruler: RulerView
    private lateinit var info: TextView
    private var scale = 1.0

    override fun liveView(): View {
        val box = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        info = text("", 13f, muted)
        box.addView(info)
        val row = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        fun button(label: String, act: () -> Unit) = Button(this).apply { text = label; setOnClickListener { act() } }
        val third = LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f)
        row.addView(button("Shorter") { setScale(adjustScale(scale, -1)) }, third)
        row.addView(button("Longer") { setScale(adjustScale(scale, 1)) }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        row.addView(button("Card") { ruler.showCard = !ruler.showCard }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        box.addView(row)
        ruler = RulerView(this)
        box.addView(ruler, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(8) })
        setScale(store().getFloat("scale", 1f).toDouble())
        return box
    }

    private fun setScale(s: Double) {
        scale = s
        val m = resources.displayMetrics
        ruler.pxPerMm = pxPerMm(m.ydpi.toDouble(), m.densityDpi, scale)
        store().edit().putFloat("scale", scale.toFloat()).apply()
        info.text = "Lay the object at the top line. Size as the phone reports (${Math.round(m.ydpi)} dpi) × ${Num.fmt(scale * 100, 2)}%. " +
            "Tap Card and lay a CNIC or bank card from the top line; if its end misses the red line, tap Shorter or Longer."
    }

    override fun onReset() {
        store().edit().clear().apply()
    }
}
