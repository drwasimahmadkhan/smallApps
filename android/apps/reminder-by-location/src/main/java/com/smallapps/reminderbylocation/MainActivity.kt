package com.smallapps.reminderbylocation

import android.annotation.SuppressLint
import android.content.Context
import android.content.Intent
import android.location.Location
import android.location.LocationListener
import android.location.LocationManager
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.provider.Settings
import android.view.View
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.view.ViewGroup.LayoutParams.WRAP_CONTENT
import android.widget.Button
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast
import com.smallapps.common.AppSpec
import com.smallapps.common.InputError
import com.smallapps.common.Permissions
import com.smallapps.common.PlaceWatch
import com.smallapps.common.ReminderEngine
import com.smallapps.common.SavedPlace
import com.smallapps.common.SpecActivity

/**
 * The live part: watching your position for arrivals at the saved places. While the screen is open the app reads GPS and
 * network fixes itself; with "Allow all the time" location it also hands the places to Android's own proximity alerts, so
 * reminders come with the app closed. All the maths is in Logic.kt and PlaceAlerts; the position never leaves the phone.
 */
class MainActivity : SpecActivity(), LocationListener {
    private val base = buildSpec()
    override val spec = AppSpec(base.title, base.tagline, base.fields) { v -> formChanged(v); base.compute(v) }

    private class Fix(val lat: Double, val lon: Double, val accuracyM: Double?, val atMs: Long)

    private val ui = Handler(Looper.getMainLooper())
    private var locations: LocationManager? = null
    private var listening = false
    private var fix: Fix? = null
    private var pending: String? = null // "use" or "add": a one-off position the user asked for
    private var pendingSince = 0L
    private var lastArrival = ""

    private lateinit var modeView: TextView
    private lateinit var positionView: TextView
    private lateinit var watchBtn: Button
    private lateinit var openOnlyBtn: Button
    private lateinit var refused: LinearLayout
    private lateinit var locationOff: LinearLayout
    private lateinit var notifyBlocked: LinearLayout
    private lateinit var closedBox: LinearLayout
    private lateinit var closedMsg: TextView
    private lateinit var arrivalsView: TextView

    private val tick = object : Runnable {
        override fun run() { checkPending(); show(); ui.postDelayed(this, 5000) }
    }

    private fun places(): List<SavedPlace>? = try { parsePlaces(currentValues()["places"]) } catch (e: InputError) { null }

    /** Every good change of the places or the gap is saved for the watcher (Android's alerts are set again when in use). */
    private fun formChanged(v: Map<String, String>) {
        try {
            PlaceWatch.update(this, parsePlaces(v["places"]), gapMinutes(v))
        } catch (e: InputError) { }
    }

    override fun liveView(): View {
        locations = getSystemService(Context.LOCATION_SERVICE) as? LocationManager
        val box = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        modeView = text("", 16f, ink, bold = true)
        box.addView(modeView)
        positionView = text("", 14f, muted).apply { setPadding(0, dp(4), 0, dp(4)) }
        box.addView(positionView)
        refused = permissionNotice("Reminders by place need ${Permissions.describe(Permissions.FINE_LOCATION)}, allowed as \"Precise\". " +
            "Your position stays on this phone. The distance table below works without it.") { startWatching() }
        box.addView(refused)
        locationOff = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; visibility = View.GONE }
        locationOff.addView(text("Location is switched off on this phone.", 15f, err))
        locationOff.addView(compactButton("Open location settings") {
            try { startActivity(Intent(Settings.ACTION_LOCATION_SOURCE_SETTINGS)) } catch (e: Exception) { }
        })
        box.addView(locationOff)
        notifyBlocked = permissionNotice("Notifications are blocked for this app, so arrivals cannot show. Allow notifications, or press Ask again.") {
            requestPermission(Permissions.POST_NOTIFICATIONS) { show() }
        }
        box.addView(notifyBlocked)

        val row1 = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        watchBtn = compactButton("Start watching") { if (PlaceWatch.mode(this) == PlaceWatch.MODE_OFF) startWatching() else stopWatching() }
        row1.addView(watchBtn, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        row1.addView(compactButton("Use my position") { askPosition("use") }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        box.addView(row1, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(6) })
        box.addView(compactButton("Add this spot as a place") { askPosition("add") }, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))

        // Background location: asked only after this explanation, and only when the user presses the button.
        closedBox = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL; visibility = View.GONE
            setPadding(dp(10), dp(8), dp(10), dp(8)); background = rounded(brandSoft)
        }
        closedMsg = text("Right now reminders come only while this screen is open. To be reminded with the app closed, Android needs " +
            "this app's location set to \"Allow all the time\". The app then hands your saved places to Android's own proximity alerts; " +
            "your position is not stored or sent anywhere. Android checks only every few minutes for a closed app, so a reminder can come " +
            "a few minutes after you arrive. You can turn it back off in Settings at any time.", 13f, ink)
        closedBox.addView(closedMsg)
        val row2 = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        row2.addView(compactButton("Allow while closed") { askBackground() }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        row2.addView(compactButton("Open settings") { openAppSettings() }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        closedBox.addView(row2, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        box.addView(closedBox, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(8) })
        openOnlyBtn = compactButton("Watch only while open") { setMode(PlaceWatch.MODE_OPEN) }.apply { visibility = View.GONE }
        box.addView(openOnlyBtn, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))

        box.addView(text("Arrivals recorded on this phone", 14f, ink, bold = true).apply { setPadding(0, dp(10), 0, 0) })
        arrivalsView = text("", 13f, muted)
        box.addView(arrivalsView)
        val row3 = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        row3.addView(compactButton("Copy arrivals here") { copyArrivals() }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        row3.addView(compactButton("Clear list") { PlaceWatch.clearLog(this); show() }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        box.addView(row3, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        show()
        return box
    }

    // ----- Watching -----

    private fun startWatching() {
        val list = places()
        if (list == null) { positionView.text = "Fix the places list below first."; positionView.setTextColor(err); return }
        requestPermission(Permissions.FINE_LOCATION, listOf(Permissions.COARSE_LOCATION)) { ok ->
            if (!ok) { refused.visibility = View.VISIBLE; show(); return@requestPermission }
            refused.visibility = View.GONE
            if (Build.VERSION.SDK_INT >= 33 && !hasPermission(Permissions.POST_NOTIFICATIONS)) {
                requestPermission(Permissions.POST_NOTIFICATIONS) { begin(list) }
            } else begin(list)
        }
    }

    private fun begin(list: List<SavedPlace>) {
        try { PlaceWatch.update(this, list, gapMinutes(currentValues())) } catch (e: InputError) { }
        setMode(if (PlaceWatch.hasBackground(this)) PlaceWatch.MODE_CLOSED else PlaceWatch.MODE_OPEN)
    }

    /** Starts (or changes) watching; a recent fix tells it which places you are already at, so they do not remind you now. */
    private fun setMode(mode: String) {
        val f = fix?.takeIf { System.currentTimeMillis() - it.atMs < 5 * 60_000 }
        val zones = f?.let { p -> places()?.let { zonesFrom(it, p.lat, p.lon) } }
        val got = PlaceWatch.start(this, mode, zones)
        if (mode == PlaceWatch.MODE_CLOSED && got != mode) Toast.makeText(this, "Android did not accept the alerts, so the app watches only while open.", Toast.LENGTH_LONG).show()
        listen()
        show()
    }

    private fun stopWatching() {
        PlaceWatch.stop(this)
        if (pending == null) unlisten()
        show()
    }

    private fun askBackground() {
        if (!hasPermission(Permissions.FINE_LOCATION)) { startWatching(); return }
        requestPermission(PlaceWatch.BACKGROUND_LOCATION) { ok ->
            if (ok && PlaceWatch.hasBackground(this)) setMode(PlaceWatch.MODE_CLOSED)
            else {
                closedMsg.text = "Location is still allowed only while the app is in use, so reminders come only while this screen is open. " +
                    "To change it: Open settings > Permissions > Location > Allow all the time."
                show()
            }
        }
    }

    private fun askPosition(what: String) {
        requestPermission(Permissions.FINE_LOCATION, listOf(Permissions.COARSE_LOCATION)) { ok ->
            if (!ok) { refused.visibility = View.VISIBLE; return@requestPermission }
            refused.visibility = View.GONE
            pending = what
            pendingSince = System.currentTimeMillis()
            listen()
            checkPending()
            show()
        }
    }

    /** A one-off position: the first fix within 50 m, or the best one after 20 seconds; given up after 90 seconds. */
    private fun checkPending() {
        val what = pending ?: return
        val f = fix
        val waited = System.currentTimeMillis() - pendingSince
        val fresh = f != null && f.atMs >= pendingSince - 30_000
        if (fresh && ((f!!.accuracyM ?: 0.0) <= 50.0 || waited > 20_000)) {
            pending = null
            if (what == "use") setField("here", positionText(f.lat, f.lon))
            else {
                val now = currentValues()["places"].orEmpty().trimEnd()
                setField("places", (if (now.isEmpty()) "" else now + "\n") + newPlaceLine(now, f.lat, f.lon))
                Toast.makeText(this, "Added at the end of the places list: give it a name and a note.", Toast.LENGTH_LONG).show()
            }
            if (PlaceWatch.mode(this) == PlaceWatch.MODE_OFF) unlisten()
        } else if (waited > 90_000) {
            pending = null
            Toast.makeText(this, "No position yet. Go outdoors or near a window, and check that Location is on.", Toast.LENGTH_LONG).show()
            if (PlaceWatch.mode(this) == PlaceWatch.MODE_OFF) unlisten()
        }
    }

    @SuppressLint("MissingPermission") // checked with hasPermission just before; a SecurityException is caught
    private fun listen() {
        val lm = locations ?: return
        if (listening || !onScreen || !hasPermission(Permissions.FINE_LOCATION)) return
        val providers = listOf(LocationManager.GPS_PROVIDER, LocationManager.NETWORK_PROVIDER).filter {
            try { lm.isProviderEnabled(it) } catch (e: Exception) { false }
        }
        locationOff.visibility = if (providers.isEmpty()) View.VISIBLE else View.GONE
        try {
            for (p in providers) {
                lm.requestLocationUpdates(p, 5000L, 5f, this)
                lm.getLastKnownLocation(p)?.let { if (System.currentTimeMillis() - it.time < 2 * 60_000) take(it) }
            }
            listening = providers.isNotEmpty()
        } catch (e: SecurityException) {
            refused.visibility = View.VISIBLE
        } catch (e: Exception) { }
    }

    private fun unlisten() {
        try { locations?.removeUpdates(this) } catch (e: Exception) { }
        listening = false
    }

    /** Keeps [location] as the current fix unless a better one came in the last 15 seconds; true when kept. */
    private fun take(location: Location): Boolean {
        val acc = if (location.hasAccuracy()) location.accuracy.toDouble() else null
        val old = fix
        val now = System.currentTimeMillis()
        // A rough network fix does not replace a better GPS fix from the last 15 seconds.
        if (old != null && now - old.atMs < 15_000 && (acc ?: 9999.0) > (old.accuracyM ?: 9999.0)) return false
        fix = Fix(location.latitude, location.longitude, acc, now)
        return true
    }

    override fun onLocationChanged(location: Location) {
        if (take(location)) {
            val f = fix!!
            val arrived = PlaceWatch.observe(this, f.lat, f.lon, f.accuracyM, f.atMs)
            if (arrived.isNotEmpty()) lastArrival = "Arrived: " + arrived.joinToString(", ")
        }
        checkPending()
        show()
    }

    override fun onProviderDisabled(provider: String) { show() }
    override fun onProviderEnabled(provider: String) { locationOff.visibility = View.GONE; unlisten(); listen() }
    @Deprecated("Needed below Android 10")
    override fun onStatusChanged(provider: String?, status: Int, extras: Bundle?) {}

    private fun copyArrivals() {
        val phone = PlaceWatch.log(this).lines().filter { it.isNotBlank() }
        if (phone.isEmpty()) { Toast.makeText(this, "No arrivals recorded yet.", Toast.LENGTH_SHORT).show(); return }
        val form = currentValues()["log"].orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }
        val added = phone.filter { it !in form }
        setField("log", (form + added).joinToString("\n"))
        Toast.makeText(this, "${added.size} arrival${if (added.size == 1) "" else "s"} added to the log below.", Toast.LENGTH_SHORT).show()
    }

    // ----- Screen -----

    private fun show() {
        if (!::modeView.isInitialized) return
        val mode = PlaceWatch.mode(this)
        modeView.text = when (mode) {
            PlaceWatch.MODE_CLOSED -> "Watching, also while the app is closed"
            PlaceWatch.MODE_OPEN -> "Watching only while this screen is open"
            else -> "Not watching: no arrival reminders will come"
        }
        modeView.setTextColor(when (mode) { PlaceWatch.MODE_CLOSED -> brand; PlaceWatch.MODE_OPEN -> ink; else -> muted })
        watchBtn.text = if (mode == PlaceWatch.MODE_OFF) "Start watching" else "Stop watching"
        closedBox.visibility = if (mode == PlaceWatch.MODE_OPEN) View.VISIBLE else View.GONE
        openOnlyBtn.visibility = if (mode == PlaceWatch.MODE_CLOSED) View.VISIBLE else View.GONE
        notifyBlocked.visibility = if (mode != PlaceWatch.MODE_OFF && ReminderEngine.notificationsBlocked(this)) View.VISIBLE else View.GONE

        val lines = ArrayList<String>()
        val f = fix
        if (pending != null) lines += "Finding your position… (outdoors or near a window is quickest)"
        if (f != null && listening) {
            val age = (System.currentTimeMillis() - f.atMs) / 1000
            lines += "Your position: ${positionText(f.lat, f.lon)} (±${f.accuracyM?.let { Math.round(it).toString() } ?: "?"} m, ${age} s ago)"
            places()?.let { list ->
                viewFrom(list, f.lat, f.lon).minByOrNull { it.distanceM }?.let { v ->
                    lines += "Nearest: ${v.place.name}, ${fmtDistance(v.distanceM)} (${statusText(v).lowercase()})"
                }
            }
        } else if (mode != PlaceWatch.MODE_OFF && listening) lines += "Waiting for a position…"
        if (mode == PlaceWatch.MODE_OPEN) lines += "Keep this screen open on the way, or allow reminders with the app closed below."
        if (lastArrival.isNotEmpty()) lines += lastArrival
        positionView.text = lines.joinToString("\n")
        positionView.setTextColor(muted)

        val log = PlaceWatch.log(this).lines().filter { it.isNotBlank() }
        arrivalsView.text = if (log.isEmpty()) "None yet." else log.takeLast(5).reversed().joinToString("\n") +
            if (log.size > 5) "\n… ${log.size - 5} more" else ""
    }

    override fun onResume() {
        super.onResume()
        // Back from Settings: the permissions may have changed.
        if (hasPermission(Permissions.FINE_LOCATION)) refused.visibility = View.GONE
        val mode = PlaceWatch.mode(this)
        if (mode == PlaceWatch.MODE_CLOSED && !PlaceWatch.hasBackground(this)) PlaceWatch.start(this, PlaceWatch.MODE_OPEN)
        if (mode != PlaceWatch.MODE_OFF && !hasPermission(Permissions.FINE_LOCATION)) {
            PlaceWatch.stop(this)
            refused.visibility = View.VISIBLE
        }
        if (PlaceWatch.mode(this) != PlaceWatch.MODE_OFF || pending != null) listen()
        ui.removeCallbacks(tick)
        ui.post(tick)
    }

    override fun onPause() {
        super.onPause()
        // Nothing of this screen runs in the background; with "Allow all the time", Android's own alerts carry on.
        ui.removeCallbacks(tick)
        unlisten()
    }

    override fun onReset() {
        PlaceWatch.stop(this)
        PlaceWatch.clearLog(this)
        unlisten()
        ui.removeCallbacksAndMessages(null)
    }
}
