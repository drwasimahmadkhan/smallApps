package com.smallapps.budgetplanner

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.fail

fun pairs(text: String?, what: String): List<Pair<String, Double>> =
    text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val p = line.split(",").map { it.trim() }
        if (p.size != 2 || p[0].isEmpty()) fail("$what line ${i + 1}: write category, amount, like \"Food, 25000\".")
        p[0] to Num.parse(p[1], "Amount on $what line ${i + 1}", min = 0.0)
    }

fun buildSpec() = AppSpec(
    title = "Budget Planner",
    tagline = "Monthly budget with category limits",
    fields = listOf(
        Field("income", "Monthly income", default = "120000"),
        Field("limits", "Limits: category, amount", FieldType.MULTILINE, "Rent, 40000\nFood, 25000\nBills, 12000\nTransport, 10000\nSchool, 15000\nOther, 8000"),
        Field("spent", "Spent so far: category, amount", FieldType.MULTILINE, "Rent, 40000\nFood, 19500\nBills, 13200\nTransport, 6000\nOther, 2500\nFood, 3000"),
        Field("day", "Day of the month today", default = "${java.time.LocalDate.now().dayOfMonth}"),
        Field("days", "Days in this month", default = "${java.time.LocalDate.now().lengthOfMonth()}"),
    ),
) { v ->
    val income = Num.parse(v["income"], "Income", min = 0.0)
    val limits = pairs(v["limits"], "Limit"); if (limits.isEmpty()) fail("Add at least one category limit.")
    val spent = pairs(v["spent"], "Spent")
    val days = Num.parseInt(v["days"], "Days in month", min = 28, max = 31)
    val day = Num.parseInt(v["day"], "Day of month", min = 1, max = days)
    val names = (limits.map { it.first } + spent.map { it.first }).distinctBy { it.lowercase() }
    fun sumFor(l: List<Pair<String, Double>>, c: String) = l.filter { it.first.equals(c, true) }.sumOf { it.second }
    val planned = limits.sumOf { it.second }; val used = spent.sumOf { it.second }
    val over = names.filter { sumFor(spent, it) > sumFor(limits, it) }
    Output(
        items = listOf("Planned" to Num.fmt(planned, 0), "Spent" to "${Num.fmt(used, 0)} (${Num.pct(if (planned > 0) used / planned * 100 else 0.0, 0)})",
            "Left in budget" to Num.fmt(planned - used, 0),
            if (income >= planned) "Unplanned income" to Num.fmt(income - planned, 0) else "Plan is above income by" to Num.fmt(planned - income, 0),
            "Can spend a day" to Num.fmt(maxOf(0.0, planned - used) / (days - day + 1), 0),
            "Over limit" to if (over.isEmpty()) "None" else over.joinToString(", ")),
        columns = listOf("Category", "Limit", "Spent", "Left"),
        rows = names.map { c -> val l = sumFor(limits, c); val s = sumFor(spent, c); listOf(c, Num.fmt(l, 0), Num.fmt(s, 0), if (s > l) "Over ${Num.fmt(s - l, 0)}" else Num.fmt(l - s, 0)) },
        note = "Spending in a category with no limit counts as over its limit.",
    )
}
