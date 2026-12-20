package com.smallapps.randomnumberanddice

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

import kotlin.random.Random

fun roll(mode: String, count: Int, lo: Long, hi: Long, unique: Boolean, rnd: Random): List<String> = when (mode) {
    "Dice (1-6)" -> List(count) { "${rnd.nextInt(1, 7)}" }
    "Coin" -> List(count) { if (rnd.nextBoolean()) "Heads" else "Tails" }
    else -> {
        if (lo > hi) fail("The lowest number must not be more than the highest.")
        val span = hi - lo + 1
        if (unique && count > span) fail("There are only $span different numbers in that range.")
        if (unique) {
            val seen = LinkedHashSet<Long>()
            while (seen.size < count) seen += rnd.nextLong(lo, hi + 1)
            seen.map { "$it" }
        } else List(count) { "${rnd.nextLong(lo, hi + 1)}" }
    }
}

/**
 * A fresh roll each time the result is worked out. The framework works it out again whenever a field changes,
 * so the "Roll number" field is the roll-again control: change it (1, 2, 3 ...) for a new roll.
 * Tests pass a seeded [rnd] so results are repeatable.
 */
fun buildSpec(rnd: Random = Random.Default) = AppSpec(
    title = "Random Number & Dice",
    tagline = "Dice, coin and numbers",
    fields = listOf(
        Field("mode", "What", FieldType.SELECT, "Dice (1-6)", listOf("Dice (1-6)", "Coin", "Number in a range")),
        Field("count", "How many", default = "2"),
        Field("lo", "Lowest number", default = "1"),
        Field("hi", "Highest number", default = "100"),
        Field("unique", "No repeats (numbers)", FieldType.CHECK, "true"),
        Field("roll", "Roll number (change it to roll again)", default = "1", help = "Any change to any field rolls again; this field is the quick way."),
    ),
) { v ->
    val mode = v["mode"]?.takeIf { it in setOf("Dice (1-6)", "Coin", "Number in a range") } ?: "Dice (1-6)"
    val count = Num.parseInt(v["count"], "How many", min = 1, max = 100)
    Num.parseInt(v["roll"], "Roll number", min = -1000000000, max = 1000000000)
    var lo = 1L; var hi = 6L
    if (mode == "Number in a range") {
        // The range only matters for numbers; a stray value there must not block a dice or coin roll.
        val a = Num.parse(v["lo"], "Lowest", min = -1e15, max = 1e15); val b = Num.parse(v["hi"], "Highest", min = -1e15, max = 1e15)
        if (a != Math.floor(a) || b != Math.floor(b)) fail("Use whole numbers for the range.")
        lo = a.toLong(); hi = b.toLong()
    }
    val r = roll(mode, count, lo, hi, v["unique"] == "true", rnd)
    val items = mutableListOf("Result" to r.joinToString("  "))
    if (mode == "Dice (1-6)" && count > 1) {
        items += "Total" to "${r.sumOf { it.toInt() }}"
        items += "Faces" to (1..6).filter { f -> r.any { it == "$f" } }.joinToString(", ") { f -> "$f×${r.count { it == "$f" }}" }
    }
    if (mode == "Coin" && count > 1) items += "Heads" to "${r.count { it == "Heads" }} of $count"
    if (mode == "Number in a range" && count > 1) items += "Sorted" to r.map { it.toLong() }.sorted().joinToString("  ")
    if (mode == "Number in a range") items += "Chance of each number" to "1 in ${Num.fmtSmart((hi - lo + 1).toDouble())}"
    Output(items = items, note = "To roll again, change the roll number (or any other field). Rolls use the phone's random generator and are fair, but not for lotteries or security.")
}
