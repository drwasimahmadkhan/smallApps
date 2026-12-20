package com.smallapps.budgetplanner

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

/**
 * Lines like "Food, 25000" or "Food, 25,000". Everything after the first comma is the amount, so
 * thousands or lakh grouping (25,000 or 1,25,000) is read correctly; a badly placed comma is refused.
 */
fun pairs(text: String?, what: String): List<Pair<String, Double>> =
    text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val cut = line.indexOf(',')
        if (cut <= 0 || line.substring(0, cut).isBlank() || line.substring(cut + 1).isBlank())
            fail("$what line ${i + 1}: write category, amount, like \"Food, 25000\".")
        line.substring(0, cut).trim() to Num.parse(line.substring(cut + 1), "the amount on $what line ${i + 1}", min = 0.0, max = 1e12)
    }

fun buildSpec() = AppSpec(
    title = "Budget Planner",
    tagline = "Monthly budget with category limits",
    fields = listOf(
        Field("income", "Monthly income", default = "120000"),
        Field("limits", "Limits: category, amount", FieldType.MULTILINE, "Rent, 40000\nFood, 25000\nBills, 12000\nTransport, 10000\nSchool, 15000\nOther, 8000"),
        Field("spent", "Spent so far: category, amount", FieldType.MULTILINE, "Rent, 40000\nFood, 19500\nBills, 13200\nTransport, 6000\nOther, 2500\nFood, 3000",
            help = "Add a line each time you spend; lines for the same category are added up."),
        Field("today", "Today", FieldType.DATE, Dates.today(), help = "Used to share what is left over the rest of this month."),
    ),
) { v ->
    val income = Num.parse(v["income"], "monthly income", min = 0.0, max = 1e12)
    val limits = pairs(v["limits"], "Limit"); if (limits.isEmpty()) fail("Add at least one category limit.")
    val spent = pairs(v["spent"], "Spent")
    val today = Dates.parse(v["today"], "today")
    val daysLeft = today.lengthOfMonth() - today.dayOfMonth + 1 // today counts as a day you can still spend
    val names = (limits.map { it.first } + spent.map { it.first }).distinctBy { it.lowercase() }
    fun sumFor(l: List<Pair<String, Double>>, c: String) = l.filter { it.first.equals(c, true) }.sumOf { it.second }
    val planned = limits.sumOf { it.second }; val used = spent.sumOf { it.second }
    if (planned <= 0) fail("The category limits add up to 0. Give at least one category a limit above 0.")
    val left = planned - used
    val over = names.filter { sumFor(spent, it) - sumFor(limits, it) > 0.005 }
    Output(
        items = listOf("Planned" to Num.fmt(planned, 0), "Spent" to "${Num.fmt(used, 0)} (${Num.pct(used / planned * 100, 0)} of plan)",
            if (left >= -0.005) "Left in budget" to Num.fmt(left, 0) else "Over budget by" to Num.fmt(-left, 0),
            if (income >= planned) "Unplanned income" to Num.fmt(income - planned, 0) else "Plan is above income by" to Num.fmt(planned - income, 0),
            "Can spend a day ($daysLeft days left, today included)" to Num.fmt(maxOf(0.0, left) / daysLeft, 0),
            "Over limit" to if (over.isEmpty()) "None" else over.joinToString(", ")),
        columns = listOf("Category", "Limit", "Spent", "Left", "Used"),
        rows = names.map { c ->
            val l = sumFor(limits, c); val s = sumFor(spent, c)
            listOf(c, Num.fmt(l, 0), Num.fmt(s, 0), if (s - l > 0.005) "Over ${Num.fmt(s - l, 0)}" else Num.fmt(l - s, 0),
                if (l > 0) Num.pct(s / l * 100, 0) else if (s > 0) "No limit" else "—")
        },
        note = "Spending in a category with no limit counts as over its limit. The daily amount shares what is left over the rest of the month.",
    )
}
