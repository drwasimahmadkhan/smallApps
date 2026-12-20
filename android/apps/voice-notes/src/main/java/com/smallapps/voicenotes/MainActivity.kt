package com.smallapps.voicenotes

import android.app.AlertDialog
import android.content.ActivityNotFoundException
import android.content.ContentValues
import android.content.Context
import android.content.Intent
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.media.MediaMetadataRetriever
import android.media.MediaPlayer
import android.media.MediaRecorder
import android.net.Uri
import android.os.Build
import android.os.Handler
import android.os.Looper
import android.os.StatFs
import android.os.SystemClock
import android.provider.MediaStore
import android.text.InputType
import android.view.Gravity
import android.view.View
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.view.ViewGroup.LayoutParams.WRAP_CONTENT
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast
import com.smallapps.common.AppSpec
import com.smallapps.common.InputError
import com.smallapps.common.Permissions
import com.smallapps.common.SpecActivity
import java.io.File
import java.time.LocalDateTime
import java.time.format.DateTimeFormatter
import java.util.Locale

/** A thin bar showing the microphone level while recording (0 to 1). */
class LevelView(context: Context) : View(context) {
    var level = 0f
        set(v) { field = v.coerceIn(0f, 1f); invalidate() }
    var track = Color.LTGRAY
    var fill = Color.RED
    private val paint = Paint(Paint.ANTI_ALIAS_FLAG)

    override fun onDraw(canvas: Canvas) {
        super.onDraw(canvas)
        paint.color = track
        canvas.drawRect(0f, 0f, width.toFloat(), height.toFloat(), paint)
        paint.color = fill
        canvas.drawRect(0f, 0f, width * level, height.toFloat(), paint)
    }
}

class MainActivity : SpecActivity() {
    private val base = buildSpec()

    // Same fields and results as buildSpec(); typed labels are also kept apart from the form, so Reset never loses them.
    override val spec = AppSpec(base.title, base.tagline, base.fields) { v ->
        try {
            val e = store().edit()
            parseNotes(v["notes"]).forEach { e.putString("label_" + fileNameFor(it.at), it.label) }
            e.apply()
        } catch (e: InputError) { }
        ui.removeCallbacks(rebuild)
        ui.postDelayed(rebuild, 50)
        base.compute(v)
    }

    private val ui = Handler(Looper.getMainLooper())
    private val rebuild = Runnable { showList() }
    private var recorder: MediaRecorder? = null
    private var recFile: File? = null
    private var recStart = 0L
    private var player: MediaPlayer? = null
    private var playing: String? = null
    private var stoppedByLeaving = false

    private lateinit var recordBtn: Button
    private lateinit var timer: TextView
    private lateinit var level: LevelView
    private lateinit var refused: LinearLayout
    private lateinit var list: LinearLayout

    private val ticker = object : Runnable {
        override fun run() {
            val r = recorder ?: return
            val ms = SystemClock.elapsedRealtime() - recStart
            timer.text = "${formatLength(ms)}  ·  up to ${MAX_MINUTES} min"
            level.level = try { r.maxAmplitude / 32767f } catch (e: Exception) { 0f }
            ui.postDelayed(this, 200)
        }
    }

    private fun dir() = File(filesDir, "notes").also { it.mkdirs() }

    override fun liveView(): View {
        val box = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        recordBtn = Button(this).apply {
            text = "● Record"
            textSize = 24f
            setTextColor(Color.WHITE)
            background = rounded(err)
            minHeight = dp(80)
            setOnClickListener { if (recorder == null) startRecording() else stopRecording(askLabel = true) }
        }
        box.addView(recordBtn, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        timer = text("Press Record and speak. Recording stops if you leave the app.", 14f, muted).apply { setPadding(0, dp(6), 0, dp(4)) }
        box.addView(timer)
        level = LevelView(this).apply { track = brandSoft; fill = err; visibility = View.GONE }
        box.addView(level, LinearLayout.LayoutParams(MATCH_PARENT, dp(8)))
        refused = permissionNotice("Recording needs ${Permissions.describe(Permissions.RECORD_AUDIO)}. Recordings stay on this phone.") {
            requestPermission(Permissions.RECORD_AUDIO) { if (it) startRecording() }
        }
        box.addView(refused)
        box.addView(text("YOUR NOTES", 12f, muted, bold = true).apply { setPadding(0, dp(12), 0, 0) })
        list = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        box.addView(list, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        return box
    }

    // ----- Recording -----

    private fun startRecording() {
        if (!onScreen || recorder != null) return
        if (!hasPermission(Permissions.RECORD_AUDIO)) {
            refused.visibility = View.VISIBLE
            requestPermission(Permissions.RECORD_AUDIO) { if (it) startRecording() }
            return
        }
        refused.visibility = View.GONE
        stopPlayback()
        val free = try { StatFs(filesDir.path).let { it.availableBlocks.toLong() * it.blockSize } } catch (e: Exception) { Long.MAX_VALUE }
        if (free < 20_000_000L) { toast("The phone is almost full: free some space before recording."); return }
        var at = LocalDateTime.now().withNano(0)
        while (File(dir(), fileNameFor(at)).exists()) at = at.plusSeconds(1)
        val file = File(dir(), fileNameFor(at))
        val rate = try { kbps(currentValues()["quality"]) } catch (e: InputError) { 32 }
        @Suppress("DEPRECATION") val r = MediaRecorder()
        try {
            r.setAudioSource(MediaRecorder.AudioSource.MIC)
            r.setOutputFormat(MediaRecorder.OutputFormat.MPEG_4)
            r.setAudioEncoder(MediaRecorder.AudioEncoder.AAC)
            r.setAudioChannels(1)
            r.setAudioEncodingBitRate(rate * 1000)
            r.setAudioSamplingRate(if (rate <= 32) 22050 else 44100)
            r.setMaxDuration(MAX_MINUTES * 60_000)
            r.setOnInfoListener { _, what, _ -> if (what == MediaRecorder.MEDIA_RECORDER_INFO_MAX_DURATION_REACHED) ui.post { stopRecording(askLabel = true) } }
            r.setOutputFile(file.path)
            r.prepare()
            r.start()
        } catch (e: Exception) {
            r.release(); file.delete()
            toast("The microphone could not be started. Is another app recording?")
            return
        }
        recorder = r; recFile = file; recStart = SystemClock.elapsedRealtime()
        recordBtn.text = "■ Stop"
        level.visibility = View.VISIBLE
        keepScreenOn(true)
        ui.post(ticker)
    }

    private fun stopRecording(askLabel: Boolean) {
        val r = recorder ?: return
        val file = recFile ?: return
        recorder = null; recFile = null
        ui.removeCallbacks(ticker)
        keepScreenOn(false)
        recordBtn.text = "● Record"
        level.visibility = View.GONE
        val ms = SystemClock.elapsedRealtime() - recStart
        val ok = try { r.stop(); true } catch (e: RuntimeException) { false }
        r.release()
        if (!ok || ms < 1000) { file.delete(); timer.text = "Too short: nothing was saved. Hold on for at least a second."; return }
        store().edit().putLong("dur_" + file.name, ms).apply()
        timer.text = "Saved, ${formatLength(ms)}."
        val at = timeOfFile(file.name) ?: return
        if (!askLabel) { sync(); return }
        val existing = try { parseNotes(currentValues()["notes"]).map { it.label } } catch (e: InputError) { emptyList() }
        labelDialog("Label this note", defaultLabel(existing)) { label ->
            store().edit().putString("label_" + file.name, label).apply()
            sync()
        }
        sync() // listed straight away with its default label; the dialog's label replaces it
    }

    // ----- The list -----

    private fun recordings(): List<Pair<LocalDateTime, Long>> =
        (dir().listFiles() ?: emptyArray()).mapNotNull { f ->
            val at = timeOfFile(f.name) ?: return@mapNotNull null
            if (f == recFile) return@mapNotNull null
            at to length(f)
        }

    private fun length(f: File): Long {
        val kept = store().getLong("dur_" + f.name, -1L)
        if (kept >= 0) return kept
        val ms = try {
            val m = MediaMetadataRetriever()
            try { m.setDataSource(f.path); m.extractMetadata(MediaMetadataRetriever.METADATA_KEY_DURATION)?.toLongOrNull() ?: 0L } finally { m.release() }
        } catch (e: Exception) { 0L }
        store().edit().putLong("dur_" + f.name, ms).apply()
        return ms
    }

    /** Brings the notes list in the form in step with the recordings on the phone, keeping every label. */
    private fun sync() {
        val files = recordings()
        val st = store()
        val kept = files.associate { (at, _) -> at to st.getString("label_" + fileNameFor(at), null) }
            .filterValues { it != null }.mapValues { it.value!! }
        val current = currentValues()["notes"].orEmpty()
        try {
            // A label typed into the dialog (kept in the store) wins over the default one already listed.
            var text = syncNotes(current, files, kept)
            for ((at, label) in kept) {
                if (parseNotes(text).any { it.at == at && it.label != label }) text = relabel(text, at, label)
            }
            if (text != current.trim()) setField("notes", text)
        } catch (e: InputError) {
            toast("The notes list below has a mistake, so new recordings are not listed there yet: ${e.message}")
        }
        showList()
    }

    private fun showList() {
        if (!::list.isInitialized) return
        list.removeAllViews()
        val v = currentValues()
        val typed = try { parseNotes(v["notes"]).associateBy { it.at } } catch (e: InputError) { emptyMap() }
        val notes = recordings().map { (at, ms) -> Note(at, ms / 1000, typed[at]?.label ?: store().getString("label_" + fileNameFor(at), null) ?: "Unlabelled") }
        if (notes.isEmpty()) { list.addView(text("No recordings yet.", 14f, muted)); return }
        val shown = try { findNotes(notes, v["search"].orEmpty().trim(), v["sort"] ?: SORTS[0]) } catch (e: InputError) { notes.sortedByDescending { it.at } }
        if (shown.isEmpty()) list.addView(text("No note matches the search below.", 14f, muted))
        shown.take(200).forEach { list.addView(row(it)) }
    }

    private fun row(n: Note): View {
        val name = fileNameFor(n.at)
        val box = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(dp(10), dp(8), dp(10), dp(6)); background = rounded(bg) }
        box.addView(text(n.label, 16f, ink, bold = true))
        box.addView(text("${n.at.format(DateTimeFormatter.ofPattern("d MMM yyyy, HH:mm", Locale.US))} · ${formatLength(n.seconds * 1000)}", 13f, muted))
        val buttons = listOf(
            compactButton(if (playing == name) "Stop" else "Play") { if (playing == name) { stopPlayback(); showList() } else play(name) },
            compactButton("Rename") { rename(n) }, compactButton("Share") { share(n) }, compactButton("Delete") { delete(n) })
        // Four buttons in a row on most phones; two rows of two on narrow screens, so no label is squeezed.
        val perRow = if (resources.configuration.screenWidthDp < 360) 2 else 4
        buttons.chunked(perRow).forEach { group ->
            val acts = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
            group.forEach { acts.addView(it, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f)) }
            box.addView(acts, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        }
        return box.also { it.layoutParams = LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(6) } }
    }

    private fun play(name: String) {
        if (recorder != null) return
        stopPlayback()
        val p = MediaPlayer()
        try {
            p.setDataSource(File(dir(), name).path)
            p.setOnCompletionListener { stopPlayback(); showList() }
            p.prepare()
            p.start()
        } catch (e: Exception) {
            p.release(); toast("This recording could not be played."); return
        }
        player = p; playing = name
        showList()
    }

    private fun stopPlayback() {
        val p = player ?: return
        player = null; playing = null
        try { p.stop() } catch (e: IllegalStateException) { }
        p.release()
    }

    private fun labelDialog(title: String, start: String, onOk: (String) -> Unit) {
        val input = EditText(this).apply { setText(start); setSelection(start.length); inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_CAP_SENTENCES }
        AlertDialog.Builder(this).setTitle(title).setView(input)
            .setPositiveButton("Save") { _, _ ->
                try { onOk(cleanLabel(input.text.toString())) } catch (e: InputError) { toast(e.message ?: "Please type a label.") }
            }
            .setNegativeButton("Cancel", null).show()
    }

    private fun rename(n: Note) {
        labelDialog("Rename note", n.label) { label ->
            store().edit().putString("label_" + fileNameFor(n.at), label).apply()
            sync()
        }
    }

    private fun delete(n: Note) {
        AlertDialog.Builder(this).setTitle("Delete this note?")
            .setMessage("“${n.label}” (${formatLength(n.seconds * 1000)}) will be removed from this phone. This cannot be undone." +
                if (store().contains("copy_" + fileNameFor(n.at))) " The copy you shared stays in Music/Voice Notes." else "")
            .setPositiveButton("Delete") { _, _ ->
                val name = fileNameFor(n.at)
                if (playing == name) stopPlayback()
                if (!File(dir(), name).delete()) { toast("The recording could not be deleted."); return@setPositiveButton }
                store().edit().remove("dur_$name").remove("label_$name").remove("copy_$name").apply()
                sync()
            }
            .setNegativeButton("Keep", null).show()
    }

    /**
     * Android lets another app read this app's private file only through a FileProvider declared in the manifest,
     * which these apps do not have. So on Android 10 and newer a copy is saved to Music/Voice Notes (no permission
     * needed there) and that copy is shared; older Android would need a storage permission, so sharing is not offered.
     */
    private fun share(n: Note) {
        if (Build.VERSION.SDK_INT < 29) { toast("Sharing needs Android 10 or newer. On this phone, play the note and record it in the other app."); return }
        val name = fileNameFor(n.at)
        val st = store()
        var uri = st.getString("copy_$name", null)?.let { Uri.parse(it) }
        if (uri != null && !readable(uri)) uri = null
        if (uri == null) {
            uri = try { copyToMusic(File(dir(), name), shareName(n.at, n.label)) } catch (e: Exception) { null }
            if (uri == null) { toast("The copy for sharing could not be saved."); return }
            st.edit().putString("copy_$name", uri.toString()).apply()
            toast("A copy was saved in Music/Voice Notes.")
        }
        val send = Intent(Intent.ACTION_SEND).setType("audio/mp4").putExtra(Intent.EXTRA_STREAM, uri)
            .putExtra(Intent.EXTRA_TEXT, n.label).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
        try { startActivity(Intent.createChooser(send, "Share voice note")) } catch (e: ActivityNotFoundException) { toast("No app on this phone can receive audio.") }
    }

    private fun readable(uri: Uri): Boolean = try { contentResolver.openInputStream(uri)?.use { true } ?: false } catch (e: Exception) { false }

    private fun copyToMusic(src: File, displayName: String): Uri? {
        val values = ContentValues().apply {
            put(MediaStore.MediaColumns.DISPLAY_NAME, displayName)
            put(MediaStore.MediaColumns.MIME_TYPE, "audio/mp4")
            put("relative_path", "Music/Voice Notes") // MediaStore.MediaColumns.RELATIVE_PATH (Android 10)
            put("is_pending", 1)                      // MediaStore.MediaColumns.IS_PENDING (Android 10)
        }
        val uri = contentResolver.insert(MediaStore.Audio.Media.EXTERNAL_CONTENT_URI, values) ?: return null
        try {
            val out = contentResolver.openOutputStream(uri) ?: throw IllegalStateException("no stream")
            out.use { o -> src.inputStream().use { it.copyTo(o) } }
            val done = ContentValues().apply { put("is_pending", 0) }
            contentResolver.update(uri, done, null, null)
        } catch (e: Exception) {
            try { contentResolver.delete(uri, null, null) } catch (x: Exception) { }
            return null
        }
        return uri
    }

    private fun toast(s: String) = Toast.makeText(this, s, Toast.LENGTH_LONG).show()

    override fun onResume() {
        super.onResume()
        if (hasPermission(Permissions.RECORD_AUDIO)) refused.visibility = View.GONE
        sync()
        if (stoppedByLeaving) { stoppedByLeaving = false; timer.text = "Recording stopped when you left the app; it was saved." }
    }

    override fun onPause() {
        // Nothing records or plays in the background: leaving the screen stops and saves the recording.
        if (recorder != null) { stopRecording(askLabel = false); stoppedByLeaving = true }
        stopPlayback()
        super.onPause()
    }

    override fun onReset() {
        // Reset clears the form only: recordings and their labels stay (the list is filled again from them).
        recorder?.let { try { it.stop() } catch (e: RuntimeException) { }; it.release() }
        recorder = null
        recFile?.let { f -> if (store().getLong("dur_" + f.name, -1L) < 0) f.delete() }
        recFile = null
        stopPlayback()
        ui.removeCallbacksAndMessages(null)
        keepScreenOn(false)
    }

    private companion object { const val MAX_MINUTES = 60 }
}
