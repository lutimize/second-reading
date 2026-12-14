# Second blind test, written down before the run (15 December 2026)

**Why a second test.** The first run on 100 unseen letters (`results/test.json`) missed three of its four targets. 21 letters got a deadline counted from a treatment date instead of the letter date (always too early, never too late), 14 of 15 letters without a reason were shown a general sentence as the reason, and several quotes carried a label in front. The code was changed with those letters in view, so they can no longer measure it.

**The new letters.** 100 letters from `data/blind2_source.json`: two new invented policies with 26 clauses, 78 new reason sentences, 10 new layouts, 4 of them with one more date. A separate AI agent wrote them. It was told not to open the code, the earlier letters or the results. The author of the code has not read them. `data/make_blind2.py` fills them in with a fixed seed and the same plan of kinds as the first test.

**One run.** No change after it. It is reported next to the first test whatever comes out.

**Targets, the same as in the Stage 2 answer**
1. 0 sentences shown without a word-for-word quote.
2. At least 95% of the 65 letters with a missing, wrong or invented clause are flagged. "cited, reason not found" does not count as flagged.
3. At most 5% false alarms on the 35 letters that cite the right clause. "cited, reason not found" is not an alarm; its number is reported.
4. Every safe date equals the hand calculation. A date that is withheld counts as a miss and is reported apart from a wrong date.

**Also reported:** the reason sentence, the right clause, and the same two comparisons (keyword search, and the same model without the checks).
