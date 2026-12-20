package com.smallapps.common

import android.annotation.SuppressLint
import android.media.AudioFormat
import android.media.AudioRecord
import android.media.MediaRecorder
import java.util.concurrent.atomic.AtomicBoolean

/**
 * Reads the microphone at 44,100 Hz, mono, 16-bit, on a background thread, while started. Start it in
 * onResume (after the RECORD_AUDIO permission is allowed) and stop it in onPause, so nothing records in
 * the background. [onBlock] gets each block of [blockSize] samples and [onError] a friendly message; both
 * run on the reading thread, so post anything shown on screen through a Handler. Nothing is saved or sent.
 *
 * The voice-recognition input is used because Android's compatibility rules ask it to have no automatic
 * gain control and a flat response, which suits measuring levels and pitch.
 */
class MicReader(private val blockSize: Int, private val onBlock: (ShortArray) -> Unit, private val onError: (String) -> Unit) {
    // One flag per start, so a slow old thread can never stop a newer one.
    private var active: AtomicBoolean? = null
    private var thread: Thread? = null

    val isRunning: Boolean get() = active?.get() == true

    fun start() {
        if (isRunning) return
        val flag = AtomicBoolean(true)
        active = flag
        thread = Thread({ loop(flag) }, "mic").also { it.start() }
    }

    /** Stops reading and waits briefly for the thread to release the microphone. */
    fun stop() {
        active?.set(false)
        active = null
        try { thread?.join(400) } catch (e: InterruptedException) { Thread.currentThread().interrupt() }
        thread = null
    }

    @SuppressLint("MissingPermission") // the activity checks RECORD_AUDIO (through reflection) before start()
    private fun loop(running: AtomicBoolean) {
        val min = AudioRecord.getMinBufferSize(RATE, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT)
        if (min <= 0) { running.set(false); onError("This phone cannot record at 44,100 Hz."); return }
        val rec = try {
            AudioRecord(MediaRecorder.AudioSource.VOICE_RECOGNITION, RATE, AudioFormat.CHANNEL_IN_MONO,
                AudioFormat.ENCODING_PCM_16BIT, maxOf(min, blockSize * 4))
        } catch (e: Exception) {
            running.set(false); onError("The microphone could not be opened."); return
        }
        try {
            if (rec.state != AudioRecord.STATE_INITIALIZED) { onError("The microphone could not be opened. Is another app using it?"); return }
            rec.startRecording()
            val block = ShortArray(blockSize)
            var filled = 0
            while (running.get()) {
                val n = rec.read(block, filled, blockSize - filled)
                if (n < 0) { onError("The microphone stopped (error $n)."); break }
                filled += n
                if (filled == blockSize) { onBlock(block.copyOf()); filled = 0 }
            }
        } catch (e: Exception) {
            onError("The microphone stopped: another app may be using it.")
        } finally {
            running.set(false)
            try { rec.stop() } catch (e: Exception) { }
            rec.release()
        }
    }

    companion object { const val RATE = 44100 }
}
