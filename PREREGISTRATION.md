# Second blind test, written down before the run (14 December 2026)

**Why a second test.** The first run on 100 unseen letters (`results/test.json`) missed three of its four targets. 21 letters got a deadline counted from a treatment date instead of the letter date (always too early, never too late), 14 of 15 letters without a reason were shown a general sentence as the reason, and several quotes carried a label in front. The code was changed with those letters in view, so they can no longer measure it.

**The new letters.** 100 letters from `data/blind2_source.json`: two new invented policies with 26 clauses, 78 new reason sentences, 10 new layouts, 4 of them with one more date. A separate AI agent wrote them. It was told not to open the code, the earlier letters or the results. The author of the code has not read them. `data/make_blind2.py` fills them in with a fixed seed and the same plan of kinds as the first test.

**One run.** No change after it. It is reported next to the first test whatever comes out.

**Targets, the same as in the Stage 2 answer**
1. 0 sentences shown without a word-for-word quote.
2. At least 95% of the 65 letters with a missing, wrong or invented clause are flagged. "cited, reason not found" does not count as flagged.
3. At most 5% false alarms on the 35 letters that cite the right clause. "cited, reason not found" is not an alarm; its number is reported.
4. Every safe date equals the hand calculation. A date that is withheld counts as a miss and is reported apart from a wrong date.

**Also reported:** the reason sentence, the right clause, and the same two comparisons (keyword search, and the same model without the checks).

# Third blind test, written down before the run (19 December 2026)

**Why a third test.** The second test (`results/blind2.json`) met all four targets, but it showed three weak spots: letters laid out as a table (reason right in 2 of 9), letters that give no reason (a general sentence shown in 5 of 15), and 6 of 35 correctly cited letters where the reason could not be matched. A second run of the same model changed 4 letters, each for the worse. The code was then changed with those letters in view, and with the letters of the two earlier sets: every question to the model is read from the start, without a reused prompt cache, and answered only in the answer format; a table cell label is not part of the reason; code now compares the model's own words on why the claim was refused (asked for before, never shown) with the lines, to keep, find or drop the reason line; a sentence in brackets ending ".)" ends a line. So those letters can no longer measure it. The development runs on them are in `results/` (`dev_v3.json`, `blind2_after_v3.json`, `test_after_v3.json`) and prove nothing.

**The new letters.** 100 letters from `data/blind3_source.json` (copied unchanged; sha256 `db6834385780de520f81c1dd2429e2502148ee5a5ff455ca5056f7b599f987ff`): two new invented policies (SFF-27-SILVERPLUS and VIG-ZR-2027, 26 clauses), 78 new reason sentences and 10 new layouts, 4 of them tables. One AI agent wrote the source. It was told not to open the code, the earlier letters or the results. A third AI agent, which did not write or change the code, wrote `data/make_blind3.py` and built the letters. Neither the author of the code (commits 85b08da and 4c19c69) nor the agent that changed it has read the source or the letters. `data/make_blind3.py` is `data/make_blind2.py` with a new fixed seed (20261219) and the same plan of kinds as the first two tests: 35 that cite the right clause, 20 that cite none, 15 that cite a clause not in the policy, 15 that cite a clause about something else, 15 that give no reason. Two changes, both in the generator, none in the source: a clause id that starts with "Part" is cited as it is, as one that starts with "Section" was in the second test (not "clause Part II(b)"), and the key records each letter's layout. The two policies are added to `data/policies.py`, word for word as in the source, because `evaluate.py` looks up the second test's policies by name only; no code that reads or scores was changed.

**One run.** Ministral 3 3B Instruct 2512 (Q4_K_M), llama.cpp build 13171 on the CPU, the settings in the README: `python evaluate.py blind3`. No change after it. It is reported next to the first two tests whatever comes out.

**Targets, the same as in the Stage 2 answer**
1. 0 sentences shown without a word-for-word quote.
2. At least 95% of the 65 letters with a missing, wrong or invented clause are flagged. "cited, reason not found" does not count as flagged.
3. At most 5% false alarms on the 35 letters that cite the right clause. "cited, reason not found" is not an alarm; its number is reported.
4. Every safe date equals the hand calculation. A date that is withheld counts as a miss and is reported apart from a wrong date.

**Also reported:** the reason sentence, the right clause, the same two comparisons (keyword search, and the same model without the checks), and the three weak spots by name: the reason in table layouts (reason right on the letters whose key says `"table": true`, layouts 1, 5, 6 and 9, and apart on layout 1, where the reason sits in a table cell), "no reason given" on the 15 letters without one (no reason sentence shown), and "cited, reason not found" on the 35 correctly cited letters. The same code is then run a second time on the same letters (`python rerun.py blind3 results/blind3.json`), and the number of letters whose page differs is reported.

**Result of the one run (19 December 2026, added after it; `results/blind3.json`, nothing in the code changed).** Two of the four targets were met, two were missed.
1. Sentences shown without a word-for-word quote: 0. Met.
2. Letters with a missing, wrong or invented clause flagged: 65/65. Met in number, but 16 of the 30 letters with a wrong or invented clause were flagged as "no clause given": the tool did not see the citation. All 16 are in VIG-ZR-2027, whose clause ids ("Part II(b)") have no digit, and the tool's clause number pattern needs one.
3. False alarms on the 35 correctly cited letters: 19/35 (18 "no clause given", all VIG-ZR-2027, and 1 "cited, but it is about something else"). Missed. "cited, reason not found": 0.
4. Safe date equal to the hand calculation: 93/100. Missed. 4 withheld, 3 too late (2 letters with an illegible date got a date from elsewhere in the letter, 1 took a date inside the reason sentence), 0 too early.

Also: reason sentence right in 85/100, right clause in 91/100. The three weak spots: reason right in 28 of the 40 table letters and in 0 of the 10 where the reason sits in a table cell (the whole row was shown); no reason shown on 12 of the 15 letters without one; "cited, reason not found" on 0 of the 35 correctly cited letters. Comparisons: the same model without the checks found the right clause in 83 and the right date in 48; a keyword search found the right clause in 79. Median 10.3 seconds per letter for the tool on the CPU. The second run (`results/blind3_second_run.json`) gave the same page for 100 of 100 letters. A first start of the run stopped at `import` before reading any letter, because it was started with `python -I`, which leaves the script's folder out of the import path; it was started again as the README says.
