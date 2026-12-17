package com.smallapps.invoicemakermobile

import com.smallapps.common.AppSpec
import com.smallapps.common.Dates
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Num
import com.smallapps.common.Output
import com.smallapps.common.Rows
import com.smallapps.common.fail

data class Item(val desc: String, val qty: Double, val rate: Double) { val amount get() = Num.round(qty * rate, 2) }

/** Lines like "Ceiling fan fitting, 8, 800": description, quantity, rate. */
fun parseItems(text: String?): List<Item> {
    val out = text.orEmpty().lines().map { it.trim() }.filter { it.isNotEmpty() }.mapIndexed { i, line ->
        val p = Rows.fields(line)
        val desc = p.dropLast(2)
        if (p.size < 3 || desc.joinToString("").isBlank()) fail("Item line ${i + 1}: write description, quantity, rate, like \"Fan fitting, 8, 800\".")
        if (desc.drop(1).any { it.replace(".", "").all(Char::isDigit) && it.isNotEmpty() })
            fail("Item line ${i + 1}: don't put commas inside numbers. Write 4500, not 4,500.")
        Item(desc.joinToString(", "), Num.parse(p[p.size - 2], "Quantity on item line ${i + 1}", positive = true, max = 1e6),
            Num.parse(p.last(), "Rate on item line ${i + 1}", min = 0.0, max = 1e9))
    }
    if (out.isEmpty()) fail("Add at least one item.")
    if (out.size > 200) fail("Keep one invoice to 200 items or fewer.")
    return out
}

/** Whole rupees without decimals; otherwise two decimals. */
fun money(x: Double): String = if (Math.abs(x - Math.rint(x)) < 0.005) Num.fmt(x, 0) else Num.fmt(x, 2)

fun buildSpec() = AppSpec(
    title = "Invoice Maker (mobile)",
    tagline = "Make and share PDF invoices",
    fields = listOf(
        Field("from", "Your business (name, phone)", FieldType.TEXT, "Hassan Electric Works, 0321-5550101"),
        Field("to", "Bill to", FieldType.TEXT, "Al-Noor Apartments"),
        Field("number", "Invoice number", FieldType.TEXT, "INV-0042"),
        Field("date", "Invoice date", FieldType.DATE, Dates.today()),
        Field("due", "Payment due in (days)", default = "15"),
        Field("items", "Items: description, quantity, rate", FieldType.MULTILINE,
            "Wiring per room, 6, 4500\nCeiling fan fitting, 8, 800\nDB box with breakers, 1, 18500\nLabour (days), 3, 2500"),
        Field("discount", "Discount (%)", default = "5"),
        Field("tax", "Sales tax (%)", default = "16", help = "Use the rate that applies to you, or 0 if you are not registered."),
        Field("advance", "Advance already paid", default = "20000"),
    ),
) { v ->
    val items = parseItems(v["items"])
    val date = Dates.parse(v["date"], "the invoice date")
    val dueDays = Num.parseInt(v["due"], "Due days", min = 0, max = 365)
    val disc = Num.parse(v["discount"], "Discount", min = 0.0, max = 100.0)
    val tax = Num.parse(v["tax"], "Sales tax", min = 0.0, max = 100.0)
    val adv = Num.parse(v["advance"], "Advance", min = 0.0, max = 1e12)
    val sub = items.sumOf { it.amount }
    val discount = Num.round(sub * disc / 100, 2)
    val taxAmt = Num.round((sub - discount) * tax / 100, 2)
    val total = sub - discount + taxAmt
    val balance = Num.round(total - adv, 2)
    val dueDate = date.plusDays(dueDays.toLong())
    val no = v["number"].orEmpty().trim()
    val text = buildString {
        append("INVOICE").append(if (no.isNotEmpty()) " $no" else "").append('\n')
        v["from"]?.trim()?.takeIf { it.isNotEmpty() }?.let { append("From: ").append(it).append('\n') }
        v["to"]?.trim()?.takeIf { it.isNotEmpty() }?.let { append("To: ").append(it).append('\n') }
        append("Date: ").append(date).append("   Due: ").append(dueDate).append("\n\n")
        items.forEachIndexed { i, it -> append("${i + 1}. ${it.desc}: ${Num.fmtSmart(it.qty, 3)} x ${money(it.rate)} = ${money(it.amount)}\n") }
        append("\nSubtotal: Rs ").append(money(sub)).append('\n')
        if (discount > 0) append("Discount ${Num.fmtSmart(disc)}%: -Rs ").append(money(discount)).append('\n')
        if (taxAmt > 0) append("Sales tax ${Num.fmtSmart(tax)}%: Rs ").append(money(taxAmt)).append('\n')
        append("Total: Rs ").append(money(total)).append('\n')
        if (adv > 0) append("Advance paid: Rs ").append(money(adv)).append('\n')
        append(if (balance >= 0) "Balance due: Rs ${money(balance)}" else "Credit to customer: Rs ${money(-balance)}")
    }
    Output(
        items = listOf((if (balance >= 0) "Balance due" else "Credit to customer") to "Rs ${money(Math.abs(balance))}",
            "Total" to "Rs ${money(total)}", "Subtotal" to "Rs ${money(sub)}", "Discount" to "Rs ${money(discount)}",
            "Sales tax" to "Rs ${money(taxAmt)}", "Due by" to Dates.long(dueDate)),
        columns = listOf("#", "Item", "Qty", "Rate", "Amount"),
        rows = items.mapIndexed { i, it -> listOf("${i + 1}", it.desc, Num.fmtSmart(it.qty, 3), money(it.rate), money(it.amount)) },
        text = text,
        note = "This app makes the invoice as text, not a PDF file. Tap Copy result and paste it into WhatsApp, SMS or email, or print it from there.",
    )
}
