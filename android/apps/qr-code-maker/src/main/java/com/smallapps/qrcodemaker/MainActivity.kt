package com.smallapps.qrcodemaker

import android.content.Intent
import android.view.View
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.view.ViewGroup.LayoutParams.WRAP_CONTENT
import android.widget.Button
import android.widget.LinearLayout
import com.smallapps.common.AppSpec
import com.smallapps.common.SpecActivity

class MainActivity : SpecActivity() {
    private val base = buildSpec()
    private var qrView: QrView? = null
    private var caption: android.widget.TextView? = null
    private var lastText: String? = null

    // Same fields and results as buildSpec(); the code drawn above is the one the result card describes.
    override val spec = AppSpec(base.title, base.tagline, base.fields) { v ->
        val made = try {
            makeCode(v)
        } catch (e: Exception) {
            showCode(null, null)
            throw e
        }
        showCode(made.first, made.second)
        describe(made.first, made.second, v["kind"])
    }

    private fun showCode(text: String?, code: QrCode?) {
        lastText = text
        qrView?.code = code
        caption?.text = if (code == null) "Fix the form below to make a code." else "Scan this with another phone's camera."
    }

    override fun liveView(): View {
        val box = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        val q = QrView(this)
        qrView = q
        box.addView(q, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        val c = text("", 14f, muted).apply { setPadding(0, dp(8), 0, 0) }
        caption = c
        box.addView(c)
        box.addView(Button(this).apply {
            text = "Share the text"
            setOnClickListener {
                val t = lastText ?: return@setOnClickListener
                val send = Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, t)
                startActivity(Intent.createChooser(send, "Share"))
            }
        }, LinearLayout.LayoutParams(WRAP_CONTENT, WRAP_CONTENT).apply { topMargin = dp(6) })
        return box
    }
}
