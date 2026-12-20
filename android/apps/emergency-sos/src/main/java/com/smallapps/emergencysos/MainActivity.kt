package com.smallapps.emergencysos

import android.annotation.SuppressLint
import android.content.ActivityNotFoundException
import android.content.Context
import android.content.Intent
import android.graphics.Color
import android.location.Location
import android.location.LocationListener
import android.location.LocationManager
import android.net.Uri
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import android.view.Gravity
import android.view.View
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.view.ViewGroup.LayoutParams.WRAP_CONTENT
import android.widget.Button
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast
import com.smallapps.common.InputError
import com.smallapps.common.Permissions
import com.smallapps.common.SpecActivity
import java.util.TimeZone

class MainActivity : SpecActivity(), LocationListener {
    override val spec = buildSpec()

    private val ui = Handler(Looper.getMainLooper())
    private var locations: LocationManager? = null
    private var searching = false
    private var startedAt = 0L
    private var best: Location? = null
    private var message = ""
    private var contacts: List<Contact> = emptyList()

    private lateinit var sos: Button
    private lateinit var status: TextView
    private lateinit var refused: LinearLayout
    private lateinit var stopBtn: Button
    private lateinit var panel: LinearLayout
    private lateinit var preview: TextView
    private lateinit var sendRow: LinearLayout

    private val ticker = object : Runnable {
        override fun run() {
            if (!searching) return
            val secs = (SystemClock.elapsedRealtime() - startedAt) / 1000
            val b = best
            status.text = if (b == null) "Finding your location… $secs s (outdoors or near a window is faster)"
            else if (!b.hasAccuracy()) "Found a rough location, trying for better… $secs s"
            else "Found to about ${b.accuracy.toInt()} m, trying for better… $secs s"
            if (secs >= WAIT_SECONDS) finish(useLastKnown = true) else ui.postDelayed(this, 1000)
        }
    }

    override fun liveView(): View {
        val box = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        sos = Button(this).apply {
            text = "SOS\nget my location"
            textSize = 26f
            setTextColor(Color.WHITE)
            setTypeface(typeface, android.graphics.Typeface.BOLD)
            background = rounded(err)
            minHeight = dp(120)
            setOnClickListener { pressSos() }
        }
        box.addView(sos, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        status = text("Press SOS: the app finds where you are once, then opens your SMS app with the message ready. You press Send.", 14f, muted)
            .apply { setPadding(0, dp(8), 0, 0) }
        box.addView(status)
        stopBtn = compactButton("Stop waiting, use what was found") { finish(useLastKnown = true) }.apply { visibility = View.GONE }
        box.addView(stopBtn, LinearLayout.LayoutParams(WRAP_CONTENT, WRAP_CONTENT))
        refused = permissionNotice("Without ${Permissions.describe(Permissions.FINE_LOCATION)} the message cannot include where you are. " +
            "You can still send it without a location.") { requestPermission(Permissions.FINE_LOCATION, listOf(Permissions.COARSE_LOCATION)) { if (anyLocation()) pressSos() } }
        box.addView(refused)

        panel = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; visibility = View.GONE; setPadding(dp(12), dp(10), dp(12), dp(10)); background = rounded(brandSoft) }
        panel.addView(text("MESSAGE", 12f, muted, bold = true))
        preview = text("", 15f, ink).apply { setTextIsSelectable(true) }
        panel.addView(preview)
        sendRow = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        panel.addView(sendRow, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        box.addView(panel, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(8) })

        val dial = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        dial.addView(compactButton("Dial 15 Police") { dialer("15") }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        dial.addView(compactButton("Dial 1122 Rescue") { dialer("1122") }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        box.addView(dial, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(8) })
        box.addView(text("The dial buttons only open the phone app with the number typed in; you press Call.", 12f, muted))
        locations = getSystemService(Context.LOCATION_SERVICE) as? LocationManager
        return box
    }

    private fun pressSos() {
        if (searching) return
        panel.visibility = View.GONE
        if (!anyLocation()) {
            refused.visibility = View.VISIBLE
            // "Approximate only" (Android 12+) is enough: the network position is used then.
            requestPermission(Permissions.FINE_LOCATION, listOf(Permissions.COARSE_LOCATION)) { if (anyLocation()) pressSos() else showMessage(null, "No location permission.") }
            return
        }
        refused.visibility = View.GONE
        val lm = locations
        // GPS needs precise location; with approximate only, the network position is used.
        val providers = (if (hasPermission(Permissions.FINE_LOCATION)) listOf(LocationManager.GPS_PROVIDER) else emptyList())
            .plus(LocationManager.NETWORK_PROVIDER)
            .filter { p -> try { lm?.isProviderEnabled(p) == true } catch (e: Exception) { false } }
        if (lm == null || providers.isEmpty()) { showMessage(lastKnown(), "Location is switched off on this phone."); return }
        best = null
        searching = true
        startedAt = SystemClock.elapsedRealtime()
        keepScreenOn(true)
        stopBtn.visibility = View.VISIBLE
        if (!listen(lm, providers)) { finish(useLastKnown = true); return }
        ui.post(ticker)
    }

    private fun anyLocation() = hasPermission(Permissions.FINE_LOCATION) || hasPermission(Permissions.COARSE_LOCATION)

    @SuppressLint("MissingPermission") // checked with hasPermission (through reflection) just before
    private fun listen(lm: LocationManager, providers: List<String>): Boolean {
        var any = false
        for (p in providers) try { lm.requestLocationUpdates(p, 1000L, 0f, this); any = true } catch (e: Exception) { }
        return any
    }

    @SuppressLint("MissingPermission")
    private fun lastKnown(): Location? {
        val lm = locations ?: return null
        val now = System.currentTimeMillis()
        return listOf(LocationManager.GPS_PROVIDER, LocationManager.NETWORK_PROVIDER)
            .mapNotNull { p -> try { lm.getLastKnownLocation(p) } catch (e: Exception) { null } }
            .filter { now - it.time < LAST_KNOWN_MAX_AGE_MS }
            .maxByOrNull { it.time }
    }

    override fun onLocationChanged(location: Location) {
        if (!searching) return
        val b = best
        // A fix that states its accuracy beats one that does not; between two, the more accurate wins.
        if (b == null || (location.hasAccuracy() && (!b.hasAccuracy() || location.accuracy < b.accuracy))) best = location
        if (location.hasAccuracy() && location.accuracy <= GOOD_ENOUGH_M) finish(useLastKnown = false)
    }

    override fun onProviderEnabled(provider: String) {}
    override fun onProviderDisabled(provider: String) {}
    @Deprecated("Needed below Android 10")
    override fun onStatusChanged(provider: String?, status: Int, extras: Bundle?) {}

    private fun stopListening() {
        searching = false
        try { locations?.removeUpdates(this) } catch (e: Exception) { }
        ui.removeCallbacks(ticker)
        keepScreenOn(false)
        stopBtn.visibility = View.GONE
    }

    private fun finish(useLastKnown: Boolean) {
        if (!searching) return
        stopListening()
        val fresh = best
        showMessage(fresh ?: if (useLastKnown) lastKnown() else null, if (fresh == null) "No new location fix." else null)
    }

    private fun showMessage(loc: Location?, problem: String?) {
        val values = currentValues()
        contacts = try { parseContacts(values["contacts"]) } catch (e: InputError) {
            Toast.makeText(this, "Fix the contact list below: ${e.message}", Toast.LENGTH_LONG).show(); emptyList()
        }
        val fix = loc?.let {
            val offset = TimeZone.getDefault().getOffset(it.time) / 60_000
            Fix(it.latitude, it.longitude, if (it.hasAccuracy()) it.accuracy.toDouble() else Double.NaN, clock(it.time, offset), old = problem != null)
        }
        message = try { fillTemplate(values["message"] ?: "", fix) } catch (e: InputError) { fillTemplate(DEFAULT_MESSAGE, fix) }
        preview.text = message
        status.text = when {
            fix == null -> "${problem ?: ""} The message says your location could not be found; you can still send it.".trim()
            fix.old -> "$problem Using the phone's last remembered location from ${fix.time}."
            fix.accuracyM.isNaN() -> "Location found. Now choose who to send it to."
            else -> "Location found to about ${fix.accuracyM.toInt()} m. Now choose who to send it to."
        }
        sendRow.removeAllViews()
        if (contacts.isEmpty()) sendRow.addView(text("No contacts yet: add them in the form below, or use Share.", 14f, err))
        else {
            if (contacts.size > 1) sendRow.addView(compactButton("Text all ${contacts.size} contacts") { sms(contacts) }.apply { minHeight = dp(52) })
            contacts.forEach { c -> sendRow.addView(compactButton("Text ${c.name}") { sms(listOf(c)) }) }
        }
        sendRow.addView(compactButton("Share… (WhatsApp and other apps)") { share() })
        panel.visibility = View.VISIBLE
    }

    /** Opens the user's own SMS app with the recipients and message filled in; the user presses Send. */
    private fun sms(to: List<Contact>) {
        val i = Intent(Intent.ACTION_SENDTO, Uri.parse("smsto:" + smsRecipients(to))).putExtra("sms_body", message)
        try { startActivity(i) } catch (e: ActivityNotFoundException) {
            Toast.makeText(this, "No SMS app was found. Use Share instead.", Toast.LENGTH_LONG).show()
        }
    }

    private fun share() {
        val i = Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, message)
        try { startActivity(Intent.createChooser(i, "Send your location with")) } catch (e: ActivityNotFoundException) {
            Toast.makeText(this, "No app can share text on this phone.", Toast.LENGTH_LONG).show()
        }
    }

    /** Opens the phone app with [number] typed in; it does not call. */
    private fun dialer(number: String) {
        try { startActivity(Intent(Intent.ACTION_DIAL, Uri.parse("tel:$number"))) } catch (e: ActivityNotFoundException) {
            Toast.makeText(this, "This device has no phone app.", Toast.LENGTH_LONG).show()
        }
    }

    override fun onResume() {
        super.onResume()
        if (anyLocation()) refused.visibility = View.GONE
    }

    override fun onPause() {
        super.onPause()
        // Location is looked up only while the screen is open: leaving it stops the search.
        if (searching) { stopListening(); status.text = "Stopped: the app left the screen. Press SOS again." }
    }

    override fun onReset() {
        stopListening()
    }

    private companion object {
        const val WAIT_SECONDS = 25
        const val GOOD_ENOUGH_M = 25f
        const val LAST_KNOWN_MAX_AGE_MS = 30 * 60_000L
    }
}
