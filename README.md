# Second Reading

A refused health insurance claim comes with a letter. This tool shows a family in India what the letter says, what it leaves out, and the last safe day to act.

**The model points, code copies.** Code cuts the letter into numbered lines, dates and clause numbers. A small open model on your own computer answers with a number only, so it cannot invent a quote. Deadlines come from a rule table in code (`second_reading/rules.py`), never from the model.

This is a proof of concept. It is not legal advice, no insurance specialist has reviewed it, and it has never been used on a real letter.

## Demo

**https://lutimize.github.io/second-reading/** opens in any browser, with nothing to install.

It shows all 100 letters of the second blind test. The page does not run the language model: its answers were recorded (`demo/record.py`) and are played back. The tool's own Python code, exactly as it ran in the second blind test (`demo/blind2_code/`), runs again in the browser (Pyodide) with those answers. `second_reading/` has been changed since. It must ask the model exactly the recorded questions, or it stops, and the page says whether the result equals `results/blind2.json`. For 96 of the 100 letters it does. For 4 the model, run again with the same settings, answered differently, each time worse; the page shows the difference, and `results/stage4_rerun_blind2.json` scores the run again (the four targets still hold). A letter you paste gets only the parts that are code (lines, dates, clause numbers, hidden names, the safe date when code alone can tell), unless you connect a model running on your own computer. `python -m pytest` checks the recordings without a model.

## Results

Two blind tests of 100 letters each. The second one was written down before the run ([PREREGISTRATION.md](PREREGISTRATION.md)) and run once.

| | Target | First test | Second test |
| --- | --- | --- | --- |
| Sentences shown without a word-for-word quote | 0 | 0 | 0 |
| Missing, wrong or invented clauses caught | 95% or more | 59/65 | 65/65 |
| False alarms on letters that cite the right clause | 5% or less | 3/35 | 0/35 |
| Safe date equal to the hand calculation | 100% | 79/100 | 100/100 |
| Reason sentence exactly right | no target | 48/100 | 78/100 |
| Right clause found | no target | 72/100 | 89/100 |

In the second test the same model without the checks found the right clause in 65 letters and the right date in 46. A keyword search found the right clause in 34.

Known failures: letters laid out as a table (reason right in 2 of 9), letters that give no reason (a general sentence shown in 5 of 15), and 6 of 35 correctly cited letters where the tool could not match the reason.

The code was changed after the second test to fix these, with its letters (and those of the earlier sets) in view, so its numbers on those letters prove nothing. On the second test's letters the reason sentence is now right in 97 of 100 (`results/blind2_after_v3.json`, a development run). Only new letters can measure the change.

## Files

- `second_reading/read.py`: one letter and one policy in, one checked page out
- `second_reading/rules.py`: the dates, with their source
- `second_reading/topics.py`: the 17 explanations, written for people to review
- `data/`: the invented policies and letters, with answer keys. All names, numbers and insurers are made up.
- `results/`: every run, including the bad ones. `test.json` is the first blind test, `blind2.json` the second. The `rerun` files are the first test's letters after the code had been changed with them in view, so they prove nothing.
- `results/dev_v3.json`, `results/blind2_after_v3.json`, `results/test_after_v3.json`: the code as changed after the second test, on letters it was changed with in view (development runs). `rerun.py` runs the same code a second time and lists the letters whose page differs (`*_second_run.json`).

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
