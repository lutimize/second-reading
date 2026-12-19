# Second Reading

A refused health insurance claim comes with a letter. This tool shows a family in India what the letter says, what it leaves out, and the last safe day to act.

**The model points, code copies.** Code cuts the letter into numbered lines, dates and clause numbers. A small open model on your own computer answers with a number only, so it cannot invent a quote. Deadlines come from a rule table in code (`second_reading/rules.py`), never from the model.

This is a proof of concept. It is not legal advice, no insurance specialist has reviewed it, and it has never been used on a real letter.

## Demo

**https://lutimize.github.io/second-reading/** opens in any browser, with nothing to install.

It shows all 100 letters of the second blind test. The page does not run the language model: its answers were recorded (`demo/record.py`) and are played back. The tool's own Python code, exactly as it ran in the second blind test (`demo/blind2_code/`), runs again in the browser (Pyodide) with those answers. `second_reading/` has been changed since. It must ask the model exactly the recorded questions, or it stops, and the page says whether the result equals `results/blind2.json`. For 96 of the 100 letters it does. For 4 the model, run again with the same settings, answered differently, each time worse; the page shows the difference, and `results/stage4_rerun_blind2.json` scores the run again (the four targets still hold). A letter you paste gets only the parts that are code (lines, dates, clause numbers, hidden names, the safe date when code alone can tell), unless you connect a model running on your own computer. `python -m pytest` checks the recordings without a model.

## Results

Three blind tests of 100 letters each. The second and the third were written down before the run ([PREREGISTRATION.md](PREREGISTRATION.md)) and run once.

| | Target | First test | Second test | Third test |
| --- | --- | --- | --- | --- |
| Sentences shown without a word-for-word quote | 0 | 0 | 0 | 0 |
| Missing, wrong or invented clauses caught | 95% or more | 59/65 | 65/65 | 65/65 |
| False alarms on letters that cite the right clause | 5% or less | 3/35 | 0/35 | 19/35 |
| Safe date equal to the hand calculation | 100% | 79/100 | 100/100 | 93/100 |
| Reason sentence exactly right | no target | 48/100 | 78/100 | 85/100 |
| Right clause found | no target | 72/100 | 89/100 | 91/100 |

In the second test the same model without the checks found the right clause in 65 letters and the right date in 46. A keyword search found the right clause in 34.

Known failures: letters laid out as a table (reason right in 2 of 9), letters that give no reason (a general sentence shown in 5 of 15), and 6 of 35 correctly cited letters where the tool could not match the reason.

The code was changed after the second test to fix these, with its letters (and those of the earlier sets) in view, so its numbers on those letters prove nothing. On the second test's letters the reason sentence is now right in 97 of 100 (`results/blind2_after_v3.json`, a development run). Only new letters can measure the change.

The third test (`results/blind3.json`) measured the changed code on 100 new letters, and it missed two of its four targets. One of the two new policies numbers its clauses like "Part II(b)", with no digit, and the tool does not read such a number as a clause: in all 34 letters of that policy that cite a clause it said "no clause given". That gave 18 false alarms on the 35 correctly cited letters (19 with one other), and 16 of the 30 letters with a wrong or invented clause were flagged only because the tool missed the citation, not because it checked it. The safe date was withheld in 4 letters, and was too late in 3: twice the letter date could not be read and the tool used another date in the letter, once it took a date inside the reason sentence. Of the three earlier weak spots, "cited, reason not found" fell to 0 of 35 and the general sentence on letters without a reason to 3 of 15, but on letters laid out as a table the reason was right in 28 of 40, and in 0 of the 10 where the reason sits in a table cell (the whole row was shown). The same model without the checks found the right clause in 83 letters and the right date in 48; a keyword search found the right clause in 79. A second run of the same code gave the same page for all 100 letters (`results/blind3_second_run.json`).

The code was changed after the third test, again with its letters (and those of the earlier sets) in view: a clause number is read against the clause numbers of the loaded policy, whatever the policy calls them; the letter date is taken only from where the letter marks it, and what cannot be read there gives no date; of a table row only the cell with the reason is shown; and before the page says "about something else" the model compares just the two clauses. On the third test's letters this gives no false alarm in 35, the right safe date in 100 of 100 and the right reason in 94 of 100 (`results/blind3_after_v4.json`), and on the first test's letters one true alarm fewer and one false alarm fewer (`results/test_after_v4.json`). These are development runs on letters the code was changed with in view, so they prove nothing. Only new letters can measure the change.

## Files

- `second_reading/read.py`: one letter and one policy in, one checked page out
- `second_reading/cite.py`: which clause the letter names, read against the policy's own clause numbers
- `second_reading/own_date.py`: which date is the letter's own
- `second_reading/rules.py`: the dates, with their source
- `second_reading/topics.py`: the 17 explanations, written for people to review
- `data/`: the invented policies and letters, with answer keys. All names, numbers and insurers are made up.
- `results/`: every run, including the bad ones. `test.json` is the first blind test, `blind2.json` the second, `blind3.json` the third. The `rerun` files are the first test's letters after the code had been changed with them in view, so they prove nothing.
- `results/dev_v3.json`, `results/blind2_after_v3.json`, `results/test_after_v3.json`: the code as changed after the second test, on letters it was changed with in view (development runs). `rerun.py` runs the same code a second time and lists the letters whose page differs (`*_second_run.json`).
- `results/dev_after_v4.json`, `results/test_after_v4.json`, `results/blind2_after_v4.json`, `results/blind3_after_v4.json`: the code as changed after the third test, on the same four sets of letters (development runs).

## Run it

Python 3.11 or later, no packages. Start [llama.cpp](https://github.com/ggml-org/llama.cpp) with Ministral 3 3B Instruct 2512 (Q4_K_M):

```
llama-server -m Ministral-3-3B-Instruct-2512-Q4_K_M.gguf --port 8096 -c 8192 -np 1 --jinja
python evaluate.py dev
```

Tests need `pytest` but no model: `python -m pytest`.

## How it was made

By Jiin Jeon for the NeuraViz AI Challenge 2026-27, with Claude (Anthropic), which wrote the code and the test letters. A separate Claude agent, told not to open the code or the results, wrote the source of the second test.

MIT licence.
