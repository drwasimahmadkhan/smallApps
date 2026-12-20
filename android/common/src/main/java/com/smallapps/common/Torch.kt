package com.smallapps.common

import android.content.Context
import android.os.Build

/**
 * The camera flash used as a torch, through CameraManager.setTorchMode (Android 6+, needs no camera permission).
 * Called through reflection so the code also compiles against the old API stubs of the local check.
 * Every call is wrapped: a phone without a flash, or with the camera busy, gives [problem] instead of a crash.
 */
class Torch private constructor(private val manager: Any?, private val cameraId: String?, initialProblem: String?) {
    /** Why the torch cannot be used (shown to the user), or null while it works. */
    var problem: String? = initialProblem
        private set

    /** True when the phone has a flash this app can switch. */
    val available: Boolean get() = cameraId != null

    /** True when the flash was last switched on by [set]. */
    var isOn = false
        private set

    /** Switches the flash; false (and [problem] says why) when it could not. */
    fun set(on: Boolean): Boolean {
        val m = manager ?: return false
        val id = cameraId ?: return false
        return try {
            m.javaClass.getMethod("setTorchMode", String::class.java, Boolean::class.javaPrimitiveType).invoke(m, id, on)
            isOn = on
            problem = null
            true
        } catch (e: Exception) {
            if (on) problem = "The flash is busy: another app may be using the camera. Close it and try again."
            isOn = false
            false
        }
    }

    companion object {
        const val NO_FLASH = "This phone has no camera flash that apps can switch on."

        fun open(context: Context): Torch {
            if (Build.VERSION.SDK_INT < 23) return Torch(null, null, "The torch needs Android 6 or newer.")
            return try {
                // Context.CAMERA_SERVICE (API 21) read by name, so the local API 16 stubs still compile.
                val service = Context::class.java.getField("CAMERA_SERVICE").get(null) as String
                val manager = context.getSystemService(service) ?: return Torch(null, null, NO_FLASH)
                val mc = Class.forName("android.hardware.camera2.CameraManager")
                val cc = Class.forName("android.hardware.camera2.CameraCharacteristics")
                val keyClass = Class.forName("android.hardware.camera2.CameraCharacteristics\$Key")
                val flashKey = cc.getField("FLASH_INFO_AVAILABLE").get(null)
                val facingKey = cc.getField("LENS_FACING").get(null)
                val back = cc.getField("LENS_FACING_BACK").getInt(null)
                val characteristics = mc.getMethod("getCameraCharacteristics", String::class.java)
                val get = cc.getMethod("get", keyClass)
                val ids = mc.getMethod("getCameraIdList").invoke(manager) as? Array<*> ?: emptyArray<Any>()
                var best: String? = null
                for (raw in ids) {
                    val id = raw as? String ?: continue
                    val ch = try { characteristics.invoke(manager, id) } catch (e: Exception) { continue }
                    if (get.invoke(ch, flashKey) != true) continue
                    if (get.invoke(ch, facingKey) == back) { best = id; break } // prefer the back camera's flash
                    if (best == null) best = id
                }
                if (best == null) Torch(null, null, NO_FLASH) else Torch(manager, best, null)
            } catch (e: Exception) {
                Torch(null, null, NO_FLASH)
            }
        }
    }
}
