package com.smallapps.deviceinfo

import android.app.ActivityManager
import android.content.Context
import android.os.Build
import android.os.Environment
import android.os.StatFs
import android.view.View
import android.view.ViewGroup
import android.view.ViewGroup.LayoutParams.WRAP_CONTENT
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.TextView
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.SpecActivity
import java.util.Locale

class MainActivity : SpecActivity() {
    override val spec = buildSpec()

    private var totalBytes = -1L
    private var freeBytes = -1L
    private lateinit var info: TextView

    override fun liveView(): View {
        val box = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        box.addView(text("${Build.MANUFACTURER.replaceFirstChar { it.uppercaseChar() }} ${Build.MODEL}", 22f, brand, bold = true))
        info = text("", 14f, ink).apply { setPadding(0, dp(6), 0, 0); setTextIsSelectable(true) }
        box.addView(info)
        box.addView(Button(this).apply { text = "Fill in this phone's storage"; setOnClickListener { fillStorage() } },
            LinearLayout.LayoutParams(WRAP_CONTENT, WRAP_CONTENT).apply { topMargin = dp(6) })
        return box
    }

    private fun readDevice() {
        val lines = ArrayList<String>()
        lines += "Brand: ${Build.BRAND} · device ${Build.DEVICE}"
        lines += "${androidName(Build.VERSION.SDK_INT)}, version ${Build.VERSION.RELEASE}"
        try {
            @Suppress("DEPRECATION")
            val fs = StatFs(Environment.getDataDirectory().path)
            @Suppress("DEPRECATION")
            val block = fs.blockSize.toLong()
            @Suppress("DEPRECATION")
            totalBytes = fs.blockCount.toLong() * block
            @Suppress("DEPRECATION")
            freeBytes = fs.availableBlocks.toLong() * block
            val used = usedPercent(totalBytes, freeBytes)
            lines += "Storage for apps and files: ${size(freeBytes)} free of ${size(totalBytes)}" +
                (used?.let { " (${Num.pct(it, 0)} used)" } ?: "")
        } catch (e: Exception) {
            lines += "Storage: could not be read"
        }
        val am = getSystemService(Context.ACTIVITY_SERVICE) as ActivityManager
        val mem = ActivityManager.MemoryInfo()
        am.getMemoryInfo(mem)
        lines += "Memory (RAM): ${size(mem.totalMem)}, ${size(mem.availMem)} free now"
        lines += "Processor cores: ${Runtime.getRuntime().availableProcessors()}"
        val m = resources.displayMetrics
        val diag = diagonalInches(m.widthPixels, m.heightPixels, m.xdpi.toDouble(), m.ydpi.toDouble())
        lines += "Screen: ${m.widthPixels} × ${m.heightPixels} px, ${m.densityDpi} dpi" +
            (diag?.let { ", about ${Num.fmt(it, 1)} in (the usable area as the phone reports it)" } ?: "")
        info.text = lines.joinToString("\n")
    }

    /** Puts this phone's storage size and free space into the form below (which recomputes the result). */
    private fun fillStorage() {
        if (totalBytes <= 0) return
        val edits = ArrayList<EditText>()
        fun walk(v: View) { if (v is EditText) edits.add(v) else if (v is ViewGroup) for (k in 0 until v.childCount) walk(v.getChildAt(k)) }
        walk(window.decorView)
        val ids = spec.fields.filter { it.type != FieldType.SELECT && it.type != FieldType.CHECK }.map { it.id }
        edits.getOrNull(ids.indexOf("total"))?.setText(String.format(Locale.US, "%.1f", totalBytes / 1e9))
        edits.getOrNull(ids.indexOf("free"))?.setText(String.format(Locale.US, "%.1f", freeBytes / 1e9))
    }

    override fun onResume() {
        super.onResume()
        readDevice()
    }
}
