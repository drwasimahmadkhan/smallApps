package com.smallapps.fractioncalculatormobile

import com.smallapps.common.AppSpec
import com.smallapps.common.Field
import com.smallapps.common.FieldType
import com.smallapps.common.Output
import com.smallapps.common.fail
import java.math.BigInteger

/** Exact fraction with BigInteger so results never overflow. Always reduced, denominator > 0. */
data class Frac(val n: BigInteger, val d: BigInteger) {
    init { require(d.signum() > 0) }
    operator fun plus(o: Frac) = of(n * o.d + o.n * d, d * o.d)
    operator fun minus(o: Frac) = of(n * o.d - o.n * d, d * o.d)
    operator fun times(o: Frac) = of(n * o.n, d * o.d)
    operator fun div(o: Frac): Frac { if (o.n.signum() == 0) fail("Cannot divide by zero."); return of(n * o.d, d * o.n) }
    override fun toString() = if (d == BigInteger.ONE) n.toString() else "$n/$d"
    fun mixed(): String {
        if (d == BigInteger.ONE || n.abs() < d) return toString()
        val (q, r) = n.abs().divideAndRemainder(d)
        return (if (n.signum() < 0) "-" else "") + "$q $r/$d"
    }
    fun toDouble() = java.math.BigDecimal(n).divide(java.math.BigDecimal(d), java.math.MathContext.DECIMAL64).toDouble()

    /**
     * The value as a decimal, worked out exactly with BigDecimal (no double rounding): "2.25", or 12 significant
     * figures with "≈" when it does not end there ("≈ 0.333333333333"). Very large or very small values use
     * powers of ten ("1 × 10^40"), so a 40-digit result is never shown with made-up digits.
     */
    fun decimal(times: Int = 1): String {
        val num = java.math.BigDecimal(n * BigInteger.valueOf(times.toLong())); val den = java.math.BigDecimal(d)
        val q = num.divide(den, java.math.MathContext(12, java.math.RoundingMode.HALF_UP))
        val exact = q.multiply(den).compareTo(num) == 0
        val s = q.stripTrailingZeros()
        val a = s.abs()
        val text = if (s.signum() != 0 && (a >= java.math.BigDecimal("1e15") || a < java.math.BigDecimal("1e-6"))) {
            val mant = s.unscaledValue().toString().trimStart('-'); val exp = mant.length - 1 - s.scale()
            val m = (if (s.signum() < 0) "-" else "") + mant.take(1) + (if (mant.length > 1) "." + mant.drop(1) else "")
            "$m × 10^$exp"
        } else s.toPlainString()
        return if (exact) text else "≈ $text"
    }

    companion object {
        fun of(n: BigInteger, d: BigInteger): Frac {
            if (d.signum() == 0) fail("Denominator cannot be zero.")
            val g = n.gcd(d).let { if (it.signum() == 0) BigInteger.ONE else it }
            val s = if (d.signum() < 0) BigInteger.ONE.negate() else BigInteger.ONE
            return Frac(n / g * s, d / g * s)
        }

        /** "3/4", "-1 1/2", "2", "0.75" */
        fun parse(text: String?, label: String): Frac {
            val t = text?.trim() ?: ""
            if (t.isEmpty()) fail("Enter $label.")
            if (t.length > 40) fail("Keep $label to 40 characters or fewer.")
            Regex("""^(-?)(\d+)\s+(\d+)\s*/\s*(\d+)$""").matchEntire(t)?.let { m ->
                val whole = BigInteger(m.groupValues[2]); val nn = BigInteger(m.groupValues[3]); val dd = BigInteger(m.groupValues[4])
                val f = of(whole * dd + nn, dd)
                return if (m.groupValues[1] == "-") of(f.n.negate(), f.d) else f
            }
            Regex("""^(-?\d+)\s*/\s*(-?\d+)$""").matchEntire(t)?.let { return of(BigInteger(it.groupValues[1]), BigInteger(it.groupValues[2])) }
            Regex("""^(-?)(\d+)(?:\.(\d+))?$""").matchEntire(t)?.let { m ->
                val dec = m.groupValues[3]
                val f = of(BigInteger(m.groupValues[2] + dec), BigInteger.TEN.pow(dec.length))
                return if (m.groupValues[1] == "-") of(f.n.negate(), f.d) else f
            }
            fail("Write $label like 3/4, 1 1/2 or 0.75.")
        }
    }
}

fun calc(a: Frac, op: String, b: Frac): Frac = when (op) {
    "+" -> a + b; "−" -> a - b; "×" -> a * b; "÷" -> a / b
    else -> fail("Choose an operation.")
}

fun buildSpec() = AppSpec(
    title = "Fraction Calculator (mobile)",
    tagline = "Fraction arithmetic",
    fields = listOf(
        Field("a", "First fraction", FieldType.TEXT, "1 1/2"),
        Field("op", "Operation", FieldType.SELECT, "+", listOf("+", "−", "×", "÷")),
        Field("b", "Second fraction", FieldType.TEXT, "3/4"),
    ),
) { v ->
    val r = calc(Frac.parse(v["a"], "the first fraction"), v["op"] ?: "+", Frac.parse(v["b"], "the second fraction"))
    val a = Frac.parse(v["a"], "the first fraction"); val b = Frac.parse(v["b"], "the second fraction")
    val op = v["op"] ?: "+"
    val lcd = a.d / a.d.gcd(b.d) * b.d
    val working = when (op) {
        "+", "−" -> "${a.n * (lcd / a.d)}/$lcd $op ${b.n * (lcd / b.d)}/$lcd"
        "×" -> "(${a.n} × ${b.n}) / (${a.d} × ${b.d})"
        else -> "${a} × ${if (b.n.signum() == 0) "?" else Frac.of(b.d, b.n).toString()}"
    }
    Output(items = listOf(
        "Result" to r.toString(), "Mixed number" to r.mixed(), "Decimal" to r.decimal(),
        "Percent" to r.decimal(100) + "%", "Working" to working,
    ))
}
