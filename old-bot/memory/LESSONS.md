# Lessons Learned
Every agent reads this before working. Added by the weekly review only.
Format: - [date] LESSON — evidence (which trade/day) — status: testing / confirmed / dropped

- [2026-12-04] Every buy plan states its stop as "% below entry vs the current 7% hard limit", and carried plans are restated when the rules change — G plan (Dec 2-3) kept a -9.79% stop / 10% trail after v2.1 set 7%; pretrade would have blocked it — status: testing
- [2026-12-04] A conditional trigger that fails at 10:00 gets one more look at midday under the same Skeptic conditions, not dropped — G closed 45.235 (> 45.00 trigger) Dec 3 and DG 138.20 (> 135.90) Dec 4, neither re-checked; small missed gains (~+$200) — status: testing
- [2026-12-04] Plan earnings-gap buys from the 10:00 ET price, not after-hours news prices, and skip if the 7% stop sits above the pre-earnings swing low — IOT stop 39.50 sat above the Dec 1 low and was hit Dec 4 (low 39.34); IOT/DOCU opened far from AH refs — status: testing
