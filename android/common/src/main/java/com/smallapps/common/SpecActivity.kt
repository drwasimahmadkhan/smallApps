package com.smallapps.common

import android.app.Activity
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.provider.Settings
import android.text.Editable
import android.text.InputType
import android.text.TextWatcher
import android.util.TypedValue
import android.view.Gravity
import android.view.View
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.view.ViewGroup.LayoutParams.WRAP_CONTENT
import android.view.WindowManager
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
 *
 * An app that also needs a live screen part (a sensor reading, a timer, a tap counter, a drawing)
 * overrides [liveView]; it is shown above the form, in a card, with the same look. Start and stop
 * sensors and timers in onResume/onPause so nothing runs while the app is in the background.
 */
abstract class SpecActivity : Activity() {
    abstract val spec: AppSpec

    private val values = HashMap<String, String>()
    private val controls = HashMap<String, View>()

    /** True while Reset rebuilds the screen, so onPause must not write the old values back. */
    protected var resetting = false
        private set
    private lateinit var results: LinearLayout
    private val handler = Handler(Looper.getMainLooper())
    private val recompute = Runnable { render() }
    private var lastCopyText = ""

    protected val ink = Color.parseColor("#1D2433")
    protected val muted = Color.parseColor("#5D6679")
    protected val brand = Color.parseColor("#3554D1")
    protected val brandSoft = Color.parseColor("#EEF1FD")
    protected val bg = Color.parseColor("#F6F7FB")
    protected val err = Color.parseColor("#B42318")

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        title = spec.title
        val prefs = saved("values")
        // A saved SELECT value that is no longer an option falls back to the field's default.
        values.putAll(spec.restore(spec.fields.associate { f -> f.id to prefs.getString(f.id, null) }))

        val root = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(dp(16), dp(12), dp(16), dp(24)) }
        root.addView(text(spec.tagline, 15f, muted).apply { setPadding(0, 0, 0, dp(12)) })
        liveView()?.let { live ->
            root.addView(card().apply { addView(live) },
                LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { bottomMargin = dp(14) })
        }
        val form = card()
        spec.fields.forEach { form.addView(fieldView(it)) }
        form.addView(Button(this).apply {
            text = "Reset"
            setOnClickListener { resetAll() }
        }, LinearLayout.LayoutParams(WRAP_CONTENT, WRAP_CONTENT).apply { topMargin = dp(8) })
        root.addView(form)
        results = card()
        root.addView(results, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(14) })
        // targetSdk 35 draws edge to edge on Android 15: fitsSystemWindows pads the screen for the
        // navigation bar and the keyboard, so the last field and the Copy button are never hidden behind them.
        setContentView(ScrollView(this).apply {
            setBackgroundColor(bg)
            fitsSystemWindows = true
            addView(root)
        })
        render()
    }

    override fun onResume() {
        super.onResume()
        onScreen = true
        // The permission dialog is a screen of its own: our screen comes back once the user has answered it.
        val p = pendingPermission
        if (p != null && p.sawPause) {
            pendingPermission = null
            // Posted, so the app's own onResume finishes first; dropped if the app left the screen meanwhile.
            handler.post { if (onScreen && !isFinishing) p.onResult(hasPermission(p.name)) }
        }
    }

    override fun onPause() {
        onScreen = false
        pendingPermission?.sawPause = true
        super.onPause()
        if (resetting) return
        val e = saved("values").edit()
        spec.toSave(values).forEach { (k, v) -> if (v == null) e.remove(k) else e.putString(k, v) }
        e.apply()
    }

    override fun onDestroy() {
        // Drop a pending recompute or permission answer, so nothing runs on (or keeps alive) a closed screen.
        handler.removeCallbacksAndMessages(null)
        super.onDestroy()
    }

    /** Called when the user presses Reset, before the screen is rebuilt; live parts clear their own data here. */
    protected open fun onReset() {}

    /** The live part of the screen, shown above the form, or null for a plain calculator screen. */
    protected open fun liveView(): View? = null

    /** Small key-value storage of this app, for live parts that keep a count or a log. */
    protected fun store() = saved("live")

    /**
     * "" when this screen runs as its own app; its own package ("com.smallapps.shopkhata") when it runs inside a suite APK
     * (android/suites), where many apps share one storage. Saved values, the live store and reminders use it, so every
     * member of a suite keeps its own data and a single app keeps the names it always had.
     */
    protected val storageScope: String by lazy { Suites.storageScope(packageName, componentName.className) }

    private fun saved(base: String) = getSharedPreferences(Suites.prefsName(base, storageScope), Context.MODE_PRIVATE)

    /** The form's current values (a copy), for live parts that use a typed setting such as a target or offset. */
    protected fun currentValues(): Map<String, String> = HashMap(values)

    /** Puts a value into a form field (for example "Use this reading"), updating the control and the result. */
    protected fun setField(id: String, value: String) {
        val f = spec.fields.firstOrNull { it.id == id } ?: return
        when (val c = controls[id]) {
            is Spinner -> f.options.indexOf(value).takeIf { it >= 0 }?.let { c.setSelection(it) }
            is CheckBox -> c.isChecked = value == "true"
            is EditText -> c.setText(value)
        }
        set(id, value)
    }

    /** A button that may shrink below the theme's minimum width, so three or four fit in one row on small phones. */
    protected fun compactButton(label: String, onClick: () -> Unit) = Button(this).apply {
        text = label
        minWidth = 0
        minimumWidth = 0
        setPadding(dp(8), paddingTop, dp(8), paddingBottom)
        setOnClickListener { onClick() }
    }

    /** Recomputes the result card, for example after the live part changed something it shows. */
    protected fun refreshResult() = render()

    // ----- Runtime permissions (the app lists them in android/apps/SLUG/permissions.txt) -----

    private class PendingPermission(val name: String, val onResult: (Boolean) -> Unit) { var sawPause = false }
    private var pendingPermission: PendingPermission? = null

    /** True between onResume and onPause. */
    protected var onScreen = false
        private set

    /**
     * Whether the user has allowed [name] (for example Permissions.RECORD_AUDIO). Before Android 6 permissions
     * are granted at install. Called through reflection because the local check compiles against old API stubs.
     */
    protected fun hasPermission(name: String): Boolean {
        if (Build.VERSION.SDK_INT < 23) return true
        return try {
            val check = Context::class.java.getMethod("checkSelfPermission", String::class.java)
            check.invoke(this, name) == PackageManager.PERMISSION_GRANTED
        } catch (e: Exception) {
            checkCallingOrSelfPermission(name) == PackageManager.PERMISSION_GRANTED
        }
    }

    /**
     * Asks Android for [name] (and [alsoAsk] in the same dialog, for example coarse location with fine) and later
     * calls [onResult] with whether [name] was allowed. The answer is read when this screen comes back after the
     * dialog, so no onRequestPermissionsResult override is needed; it may never come if the user leaves the app,
     * so apps also check [hasPermission] in onResume. [onResult] runs on the main thread, after the app's onResume.
     * The permission must be listed in the app's permissions.txt, or Android refuses it without a dialog.
     */
    protected fun requestPermission(name: String, alsoAsk: List<String> = emptyList(), onResult: (Boolean) -> Unit) {
        if (hasPermission(name)) { handler.post { if (!isFinishing) onResult(true) }; return }
        try {
            val ask = Activity::class.java.getMethod("requestPermissions", Array<String>::class.java, Int::class.javaPrimitiveType)
            pendingPermission = PendingPermission(name, onResult)
            ask.invoke(this, (listOf(name) + alsoAsk).distinct().toTypedArray(), PERMISSION_REQUEST)
        } catch (e: Exception) {
            pendingPermission = null
            handler.post { if (!isFinishing) onResult(false) }
        }
    }

    /** Opens this app's page in the phone's Settings, where a permission refused with "Don't ask again" can be allowed. */
    protected fun openAppSettings() {
        try {
            startActivity(Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.fromParts("package", packageName, null)))
        } catch (e: Exception) {
            // In a suite the phone lists the suite's name, not this member's.
            val name = if (storageScope.isEmpty()) spec.title else applicationInfo.loadLabel(packageManager).toString()
            Toast.makeText(this, "Open Settings > Apps > $name > Permissions.", Toast.LENGTH_LONG).show()
        }
    }

    /**
     * A friendly line with "Ask again" and "Open settings" buttons, for the live card while a permission is
     * refused. It starts hidden: set its visibility to VISIBLE while the permission is missing.
     */
    protected fun permissionNotice(message: String, onAskAgain: () -> Unit): LinearLayout {
        val box = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; visibility = View.GONE; setPadding(0, dp(6), 0, dp(6)) }
        box.addView(text(message, 15f, err))
        val row = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        row.addView(compactButton("Ask again") { onAskAgain() }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        row.addView(compactButton("Open settings") { openAppSettings() }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        box.addView(row, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        return box
    }

    // ----- Screen helpers for live parts -----

    /** Keeps the screen on (only while something runs, such as a timer or a measurement). */
    protected fun keepScreenOn(on: Boolean) {
        if (on) window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        else window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
    }

    /** Full screen brightness for this app's window (a screen light), or back to the phone's own setting. */
    protected fun fullBrightness(on: Boolean) {
        val lp = window.attributes
        lp.screenBrightness = if (on) 1f else WindowManager.LayoutParams.BRIGHTNESS_OVERRIDE_NONE
        window.attributes = lp
    }

    private fun resetAll() {
        resetting = true
        saved("values").edit().clear().apply()
        onReset()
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
        controls[f.id] = control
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
        lastCopyText = copy.toString().trim()
        results.addView(Button(this).apply {
            text = "Copy result"
            setOnClickListener {
                val cm = getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
                cm.setPrimaryClip(ClipData.newPlainText(spec.title, lastCopyText))
                Toast.makeText(this@SpecActivity, "Copied", Toast.LENGTH_SHORT).show()
            }
        }, LinearLayout.LayoutParams(WRAP_CONTENT, WRAP_CONTENT).apply { topMargin = dp(10) })
    }

    private fun row(cells: List<String>, header: Boolean) = TableRow(this).apply {
        cells.forEach { addView(text(it, 13f, if (header) muted else ink, bold = header).apply { setPadding(dp(6), dp(4), dp(10), dp(4)) }) }
    }

    protected fun card() = LinearLayout(this).apply {
        orientation = LinearLayout.VERTICAL
        setPadding(dp(16), dp(14), dp(16), dp(16))
        background = rounded(Color.WHITE)
    }

    protected fun rounded(color: Int) = GradientDrawable().apply { setColor(color); setCornerRadius(dp(12).toFloat()) }

    protected fun text(s: String, size: Float, color: Int, bold: Boolean = false) = TextView(this).apply {
        text = s
        setTextSize(TypedValue.COMPLEX_UNIT_SP, size)
        setTextColor(color)
        if (bold) setTypeface(typeface, Typeface.BOLD)
    }

    private companion object { const val PERMISSION_REQUEST = 7301 }

    protected fun dp(v: Int) = TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_DIP, v.toFloat(), resources.displayMetrics).toInt()
}
