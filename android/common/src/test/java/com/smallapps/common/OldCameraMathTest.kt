package com.smallapps.common

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Test

class OldCameraMathTest {
    @Test fun displayOrientationFollowsTheAndroidDocs() {
        // Most back cameras are mounted at 90 degrees: a portrait screen (rotation 0) turns the preview 90.
        assertEquals(90, OldCameraMath.displayOrientation(90, 0))
        assertEquals(0, OldCameraMath.displayOrientation(90, 90))      // landscape, turned left
        assertEquals(180, OldCameraMath.displayOrientation(90, 270))   // landscape, turned right: (90 - 270 + 360) % 360
        assertEquals(270, OldCameraMath.displayOrientation(270, 0))    // a sensor mounted upside down (Nexus 5X)
        // Front camera at 270 in portrait: (360 - (270 + 0) % 360) % 360 = 90.
        assertEquals(90, OldCameraMath.displayOrientation(270, 0, front = true))
        assertThrows(IllegalArgumentException::class.java) { OldCameraMath.displayOrientation(45, 0) }
    }

    @Test fun previewSizeAndZoomSteps() {
        val sizes = listOf(1920 to 1080, 1280 to 720, 1280 to 960, 640 to 480, 3840 to 2160)
        // 1280 x 720 asked: exact match; 4K is over the limit and never chosen.
        assertEquals(1280 to 720, OldCameraMath.choosePreviewSize(sizes, 1280, 720))
        // 1000 x 750 = 750,000 pixels: 640 x 480 is 442,800 away, 1280 x 720 is 171,600 away, 1280 x 960 is 478,800 away.
        assertEquals(1280 to 720, OldCameraMath.choosePreviewSize(sizes, 1000, 750))
        assertNull(OldCameraMath.choosePreviewSize(listOf(3840 to 2160), 1280, 720))
        val ratios = listOf(100, 102, 104, 108, 150, 200, 250, 300, 400)
        assertEquals(5, OldCameraMath.zoomIndex(ratios, 2.0))
        assertEquals(4, OldCameraMath.zoomIndex(ratios, 1.6)) // 150 is 10 away, 200 is 40 away
        assertEquals("2.5×", OldCameraMath.zoomText(250)); assertEquals("4×", OldCameraMath.zoomText(400)); assertEquals("1×", OldCameraMath.zoomText(102))
    }
}
