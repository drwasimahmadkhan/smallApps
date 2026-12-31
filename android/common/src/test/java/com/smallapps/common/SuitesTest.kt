package com.smallapps.common

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class SuitesTest {
    private fun spec(title: String, tagline: String) = AppSpec(title, tagline, emptyList()) { Output() }
    private fun app(slug: String, title: String, tagline: String) = SuiteApp(slug, String::class.java) { spec(title, tagline) }

    private val suite = Suite("smallApps Test", listOf(
        SuiteGroup("Money", listOf(
            app("loan-emi-calculator-mobile", "Loan EMI Calculator (mobile)", "Installment and schedule"),
            app("udhaar-credit-book", "Udhaar (Credit) Book", "Track money given and taken"),
        )),
        SuiteGroup("Phone", listOf(
            app("wifi-qr-share", "Wi\u2011Fi QR Share", "Share Wi-Fi via QR"),
            app("to-do-and-tasks", "To-Do & Tasks", "Tasks with due dates and reminders"),
            app("blood-pressure-diary", "Blood Pressure Diary", "Readings with category and trend"),
        )),
    ))

    @Test fun itemsComeFromEachMembersSpecInSuiteOrder() {
        val items = Suites.items(suite)
        assertEquals(5, suite.size)
        assertEquals(listOf("loan-emi-calculator-mobile", "udhaar-credit-book", "wifi-qr-share", "to-do-and-tasks", "blood-pressure-diary"),
            items.map { it.slug })
        assertEquals(SuiteItem("Money", "udhaar-credit-book", "Udhaar (Credit) Book", "Track money given and taken"), items[1])
    }

    @Test fun aMemberWhoseSpecFailsIsStillListed() {
        val broken = Suite("S", listOf(SuiteGroup("G", listOf(SuiteApp("shop-khata", String::class.java) { error("boom") }))))
        assertEquals(listOf(SuiteItem("G", "shop-khata", "Shop khata", "")), Suites.items(broken))
    }

    @Test fun normalizeDropsCaseAndPunctuation() {
        assertEquals("to do tasks", Suites.normalize("  To-Do & Tasks "))
        assertEquals("udhaar credit book", Suites.normalize("Udhaar (Credit) Book"))
        // A non-breaking hyphen (U+2011) is punctuation too.
        assertEquals("wi fi qr share", Suites.normalize("Wi\u2011Fi QR Share"))
        assertEquals("", Suites.normalize(" -- "))
    }

    @Test fun everyWordMustAppearInAnyOrder() {
        assertTrue(Suites.matches("diary blood", "Blood Pressure Diary", "Readings"))
        assertTrue(Suites.matches("PRESS", "Blood Pressure Diary"))
        assertFalse(Suites.matches("blood sugar", "Blood Pressure Diary", "Readings with category and trend"))
        // The tagline and the group count too.
        assertTrue(Suites.matches("installment", "Loan EMI Calculator (mobile)", "Installment and schedule"))
        assertTrue(Suites.matches("money emi", "Loan EMI Calculator (mobile)", "Installment and schedule", "Money"))
    }

    @Test fun aWordMaySkipTheSpacesAndHyphensOfAName() {
        assertTrue(Suites.matches("wifi", "Wi\u2011Fi QR Share"))
        assertTrue(Suites.matches("todo", "To-Do & Tasks"))
        assertTrue(Suites.matches("Wi-Fi", "Wi\u2011Fi QR Share"))
        assertFalse(Suites.matches("wifu", "Wi\u2011Fi QR Share"))
    }

    @Test fun aBlankQueryFitsEverything() {
        assertTrue(Suites.matches("", "anything"))
        assertTrue(Suites.matches("  & - ", "anything"))
    }

    @Test fun searchKeepsGroupsInOrderAndDropsEmptyOnes() {
        val items = Suites.items(suite)
        val all = Suites.search(items, "")
        assertEquals(listOf("Money", "Phone"), all.map { it.first })
        assertEquals(listOf(2, 3), all.map { it.second.size })

        val credit = Suites.search(items, "credit")
        assertEquals(listOf("Money"), credit.map { it.first })
        assertEquals(listOf("udhaar-credit-book"), credit.single().second.map { it.slug })

        // "share" is only in the Phone group; "tasks" finds To-Do by its title.
        assertEquals(listOf("wifi-qr-share"), Suites.search(items, "share").single().second.map { it.slug })
        assertEquals(listOf("to-do-and-tasks"), Suites.search(items, "tasks").single().second.map { it.slug })
        // The folder name is searched too.
        assertEquals(listOf("blood-pressure-diary"), Suites.search(items, "pressure-diary").single().second.map { it.slug })
        assertEquals(emptyList<Pair<String, List<SuiteItem>>>(), Suites.search(items, "camera"))
    }

    @Test fun countLine() {
        assertEquals("35 apps", Suites.countLine(35, 35))
        assertEquals("3 of 35 apps", Suites.countLine(3, 35))
        assertEquals("0 of 35 apps", Suites.countLine(0, 35))
        assertEquals("1 app", Suites.countLine(1, 1))
    }

    @Test fun aSuiteIsCheckedWhenMade() {
        assertThrows(IllegalArgumentException::class.java) { Suite(" ", listOf(SuiteGroup("G", listOf(app("a", "A", ""))))) }
        assertThrows(IllegalArgumentException::class.java) { Suite("S", emptyList()) }
        assertThrows(IllegalArgumentException::class.java) { Suite("S", listOf(SuiteGroup("G", emptyList()))) }
        val e = assertThrows(IllegalArgumentException::class.java) {
            Suite("S", listOf(SuiteGroup("G", listOf(app("notes", "Notes", ""))), SuiteGroup("H", listOf(app("notes", "Notes", "")))))
        }
        assertTrue(e.message!!.contains("listed twice: notes"))
    }

    @Test fun aSingleAppKeepsItsOldStorageNames() {
        assertEquals("", Suites.storageScope("com.smallapps.shopkhata", "com.smallapps.shopkhata.MainActivity"))
        assertEquals("", Suites.storageScope("com.smallapps.a99namesofallah", "com.smallapps.a99namesofallah.MainActivity"))
        assertEquals("values", Suites.prefsName("values", ""))
        assertEquals("live", Suites.prefsName("live", ""))
        assertEquals("reminders", Suites.prefsName("reminders", ""))
    }

    @Test fun eachSuiteMemberGetsItsOwnStorage() {
        val water = Suites.storageScope("com.smallapps.suites.healthfitness", "com.smallapps.waterreminder.MainActivity")
        val pills = Suites.storageScope("com.smallapps.suites.healthfitness", "com.smallapps.medicinereminder.MainActivity")
        assertEquals("com.smallapps.waterreminder", water)
        assertEquals("values.com.smallapps.waterreminder", Suites.prefsName("values", water))
        assertEquals("reminders.com.smallapps.medicinereminder", Suites.prefsName("reminders", pills))
        // The suite's own launcher is in the suite's package.
        assertEquals("", Suites.storageScope("com.smallapps.suites.healthfitness", "com.smallapps.suites.healthfitness.MainActivity"))
        // A class name without a package is never mistaken for a scope.
        assertEquals("", Suites.storageScope("com.smallapps.x", "MainActivity"))
    }

    @Test fun titleFromSlug() {
        assertEquals("Shop khata", Suites.titleFromSlug("shop-khata"))
        assertEquals("99 names of allah", Suites.titleFromSlug("99-names-of-allah"))
    }
}
