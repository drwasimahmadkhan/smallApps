package com.smallapps.common

import android.app.Activity
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.text.Editable
import android.text.InputType
import android.text.TextWatcher
import android.util.TypedValue
import android.view.Gravity
import android.view.View
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.view.ViewGroup.LayoutParams.WRAP_CONTENT
import android.widget.AdapterView
import android.widget.ArrayAdapter
import android.widget.Button
import android.widget.CheckBox
import android.widget.EditText
import android.widget.HorizontalScrollView
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.Spinner
import android.widget.TableLayout
import android.widget.TableRow
import android.widget.TextView
import android.widget.Toast

/**
 * Renders an [AppSpec] as a scrollable form with live results.
 * Plain framework views only (no AndroidX), so apps stay tiny and fast.
 */
abstract class SpecActivity : Activity() {
    abstract val spec: AppSpec

    private val values = HashMap<String, String>()
    private lateinit var results: LinearLayout
    private val handler = Handler(Looper.getMainLooper())
    private val recompute = Runnable { render() }
    private val clearClipboard = Runnable { clearCopiedClip() }
    private var copiedText: String? = null
    private var resetting = false

    private val ink = Color.parseColor("#1D2433")
    private val muted = Color.parseColor("#5D6679")
    private val brand = Color.parseColor("#3554D1")
    private val brandSoft = Color.parseColor("#EEF1FD")
    private val bg = Color.parseColor("#F6F7FB")
    private val err = Color.parseColor("#B42318")

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        title = spec.title
        val prefs = getSharedPreferences("values", Context.MODE_PRIVATE)
        spec.fields.forEach { f -> values[f.id] = prefs.getString(f.id, f.default) ?: f.default }

        val root = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(dp(16), dp(12), dp(16), dp(24)) }
        root.addView(text(spec.tagline, 15f, muted).apply { setPadding(0, 0, 0, dp(12)) })
        val form = card()
        spec.fields.forEach { form.addView(fieldView(it)) }
        form.addView(Button(this).apply {
            text = getString(R.string.spec_reset)
            setOnClickListener { resetAll() }
        }, LinearLayout.LayoutParams(WRAP_CONTENT, WRAP_CONTENT).apply { topMargin = dp(8) })
        root.addView(form)
        results = card()
        root.addView(results, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(14) })
        // fitsSystemWindows applies the system-bar insets as padding on targetSdk 35 edge-to-edge.
        setContentView(ScrollView(this).apply {
            setBackgroundColor(bg)
            fitsSystemWindows = true
            addView(root)
        })
        render()
    }

    override fun onPause() {
        super.onPause()
        if (resetting) return
        val e = getSharedPreferences("values", Context.MODE_PRIVATE).edit()
        spec.toSave(values).forEach { (k, v) -> if (v == null) e.remove(k) else e.putString(k, v) }
        e.apply()
    }

    override fun onDestroy() {
        handler.removeCallbacksAndMessages(null)
        clearCopiedClip()
        super.onDestroy()
    }

    private fun resetAll() {
        resetting = true
        getSharedPreferences("values", Context.MODE_PRIVATE).edit().clear().apply()
        recreate()
    }

    private fun fieldView(f: Field): View {
        val box = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(0, dp(6), 0, dp(6)) }
        if (f.type != FieldType.CHECK) box.addView(text(f.label, 14f, ink, bold = true))
        val control: View = when (f.type) {
            FieldType.SELECT -> Spinner(this).apply {
                adapter = ArrayAdapter(this@SpecActivity, android.R.layout.simple_spinner_dropdown_item, f.options)
                setSelection(f.options.indexOf(values[f.id]).coerceAtLeast(0))
                onItemSelectedListener = object : AdapterView.OnItemSelectedListener {
                    override fun onItemSelected(p: AdapterView<*>?, v: View?, pos: Int, id: Long) { set(f.id, f.options[pos]) }
                    override fun onNothingSelected(p: AdapterView<*>?) {}
                }
            }
            FieldType.CHECK -> CheckBox(this).apply {
                text = f.label
                isChecked = values[f.id] == "true"
                setOnCheckedChangeListener { _, c -> set(f.id, c.toString()) }
            }
            else -> EditText(this).apply {
                setText(values[f.id])
                inputType = when (f.type) {
                    FieldType.NUMBER -> InputType.TYPE_CLASS_NUMBER or InputType.TYPE_NUMBER_FLAG_DECIMAL or InputType.TYPE_NUMBER_FLAG_SIGNED
                    FieldType.MULTILINE -> InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_MULTI_LINE
                    FieldType.DATE -> InputType.TYPE_CLASS_DATETIME or InputType.TYPE_DATETIME_VARIATION_DATE
                    else -> InputType.TYPE_CLASS_TEXT
                }
                if (f.type == FieldType.MULTILINE) { minLines = 4; gravity = Gravity.TOP or Gravity.START }
                if (f.type == FieldType.DATE) hint = "YYYY-MM-DD"
                addTextChangedListener(object : TextWatcher {
                    override fun beforeTextChanged(s: CharSequence?, a: Int, b: Int, c: Int) {}
                    override fun onTextChanged(s: CharSequence?, a: Int, b: Int, c: Int) {}
                    override fun afterTextChanged(s: Editable?) { set(f.id, s?.toString() ?: "") }
                })
            }
        }
        box.addView(control, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        if (f.help.isNotEmpty()) box.addView(text(f.help, 12f, muted))
        return box
    }

    private fun set(id: String, v: String) {
        if (values[id] == v) return
        values[id] = v
        handler.removeCallbacks(recompute)
        handler.postDelayed(recompute, 150)
    }

    private fun render() {
        results.removeAllViews()
        results.addView(text("RESULT", 12f, muted, bold = true))
        val out = try {
            spec.compute(HashMap(values))
        } catch (e: InputError) {
            results.addView(text(e.message ?: "Please check your inputs.", 15f, err))
            return
        } catch (e: Exception) {
            results.addView(text("Something went wrong. Please check your inputs.", 15f, err))
            return
        }
        val copy = StringBuilder()
        out.items.forEachIndexed { i, (label, value) ->
            val row = LinearLayout(this).apply {
                orientation = LinearLayout.VERTICAL
                setPadding(dp(12), dp(8), dp(12), dp(8))
                background = rounded(if (i == 0) brandSoft else bg)
            }
            row.addView(text(label, 13f, muted))
            row.addView(text(value, if (i == 0) 24f else 17f, if (i == 0) brand else ink, bold = true))
            results.addView(row, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(8) })
            copy.append(label).append(": ").append(value).append('\n')
        }
        out.text?.let {
            results.addView(text(it, 14f, ink).apply {
                typeface = Typeface.MONOSPACE
                setTextIsSelectable(true)
                setPadding(dp(10), dp(10), dp(10), dp(10))
                background = rounded(bg)
            }, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(8) })
            copy.append(it).append('\n')
        }
        if (out.columns.isNotEmpty()) {
            val table = TableLayout(this)
            table.addView(row(out.columns, header = true))
            out.rows.take(500).forEach { table.addView(row(it, header = false)) }
            results.addView(HorizontalScrollView(this).apply { addView(table) },
                LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(8) })
            copy.append(out.columns.joinToString("\t")).append('\n')
            out.rows.forEach { copy.append(it.joinToString("\t")).append('\n') }
        }
        if (out.note.isNotEmpty()) results.addView(text(out.note, 13f, muted).apply { setPadding(0, dp(8), 0, 0) })
        val copyText = copy.toString().trim()
        results.addView(Button(this).apply {
            text = getString(R.string.spec_copy_result)
            setOnClickListener { copyResult(copyText) }
        }, LinearLayout.LayoutParams(WRAP_CONTENT, WRAP_CONTENT).apply { topMargin = dp(10) })
    }

    private fun copyResult(text: String) {
        val cm = getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
        val clip = ClipData.newPlainText(spec.title, text)
        markSensitive(clip)
        cm.setPrimaryClip(clip)
        Toast.makeText(this, "Copied", Toast.LENGTH_SHORT).show()
        copiedText = text
        handler.removeCallbacks(clearClipboard)
        handler.postDelayed(clearClipboard, CLIPBOARD_CLEAR_MS)
    }

    /** Flag copied results as sensitive on Android 13+ so the system can hide the clipboard preview. */
    private fun markSensitive(clip: ClipData) {
        if (Build.VERSION.SDK_INT < 33) return
        try {
            val bundleClass = Class.forName("android.os.PersistableBundle")
            val extras = bundleClass.getDeclaredConstructor().newInstance()
            bundleClass.getMethod("putBoolean", String::class.java, Boolean::class.javaPrimitiveType)
                .invoke(extras, "android.content.extra.IS_SENSITIVE", true)
            val desc = clip.description
            desc.javaClass.getMethod("setExtras", bundleClass).invoke(desc, extras)
        } catch (_: Exception) {
            // Still copy the text if this runtime cannot mark the clip.
        }
    }

    private fun clearCopiedClip() {
        val text = copiedText ?: return
        copiedText = null
        val cm = getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
        val clip = cm.primaryClip ?: return
        if (clip.description?.label?.toString() != spec.title) return
        if (clip.itemCount == 0 || clip.getItemAt(0)?.text?.toString() != text) return
        try {
            if (Build.VERSION.SDK_INT >= 28) {
                cm.javaClass.getMethod("clearPrimaryClip").invoke(cm)
                return
            }
        } catch (_: Exception) {
            // Fall back to replacing the clip below.
        }
        cm.setPrimaryClip(ClipData.newPlainText("", ""))
    }

    private fun row(cells: List<String>, header: Boolean) = TableRow(this).apply {
        cells.forEach { addView(text(it, 13f, if (header) muted else ink, bold = header).apply { setPadding(dp(6), dp(4), dp(10), dp(4)) }) }
    }

    private fun card() = LinearLayout(this).apply {
        orientation = LinearLayout.VERTICAL
        setPadding(dp(16), dp(14), dp(16), dp(16))
        background = rounded(Color.WHITE)
    }

    private fun rounded(color: Int) = GradientDrawable().apply { setColor(color); setCornerRadius(dp(12).toFloat()) }

    private fun text(s: String, size: Float, color: Int, bold: Boolean = false) = TextView(this).apply {
        text = s
        setTextSize(TypedValue.COMPLEX_UNIT_SP, size)
        setTextColor(color)
        if (bold) setTypeface(typeface, Typeface.BOLD)
    }

    private fun dp(v: Int) = TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_DIP, v.toFloat(), resources.displayMetrics).toInt()

    private companion object {
        const val CLIPBOARD_CLEAR_MS = 30_000L
    }
}
