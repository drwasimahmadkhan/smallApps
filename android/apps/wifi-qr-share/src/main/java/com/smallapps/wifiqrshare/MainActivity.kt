package com.smallapps.wifiqrshare

import android.view.View
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.view.ViewGroup.LayoutParams.WRAP_CONTENT
import android.widget.LinearLayout
import android.widget.TextView
import com.smallapps.common.AppSpec
import com.smallapps.common.SpecActivity

class MainActivity : SpecActivity() {
    private val base = buildSpec()
    private var qrView: QrView? = null
    private var caption: TextView? = null

    // Same fields and results as buildSpec(); the code drawn above is the one the result card describes.
    override val spec = AppSpec(base.title, base.tagline, base.fields) { v ->
        val w = try {
            wifiCode(v)
        } catch (e: Exception) {
            qrView?.code = null
            caption?.text = "Fix the form below to make the Wi-Fi code."
            throw e
        }
        qrView?.code = w.code
        caption?.text = "Guests scan this to join \"${v["ssid"].orEmpty()}\"."
        describe(w, v)
    }

    override fun liveView(): View {
        val box = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        val q = QrView(this)
        qrView = q
        box.addView(q, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        val c = text("", 14f, muted).apply { setPadding(0, dp(8), 0, 0) }
        caption = c
        box.addView(c)
        return box
    }
}
