# Code companion — a self-improving prompt layer


```
00-starting-point/     NOTES.md            prompts as constants — the baseline
01-versioned-rows/     models.py           PromptVersion / ABTest / PromptFeedback
                       register_prompt.py  publish a version (deactivate prior)
02-resolve-at-request/ resolve_prompt.py   drop-in for FOO_PROMPT.format(...)
                       select_version.py    A/B-aware version picker (+ usage++)
03-score-from-outcomes/ implicit_signals.py downstream outcomes -> success/failure
                       scorer.py           combined_score = explicit·0.4 + implicit·0.6
04-ab-routing/         start_test.py       register variant + open 90/10 test
05-pick-winner/        evaluate.py         min-samples / >=10pt / hard-stop -> promote
06-optimize-loop/      optimizer.py        rewrite underperformers -> PENDING suggestion
07-the-trap/           duplicate_running_abtests.py   the scalar_one_or_none crash + fix
```

## Suggested reading order

1. `00-starting-point/NOTES.md` — why "constant + vibes" stalls.
2. `01-versioned-rows/` — the prompt becomes data.
3. `02-resolve-at-request/` — free iteration (row, not deploy) + fallback.
4. `03-score-from-outcomes/` — **the crux**: outcomes, not opinions.
5. `04`–`05` — A/B routing + winner rules.
6. `06-optimize-loop/` — rewrite the losers; the loop closes.
7. `07-the-trap/` — the one bug that took it all down.

## The one idea

```
combined_score = explicit·0.4 + implicit·0.6
   implicit = a real downstream outcome (CFP accepted, post published, lead converted)
```

Never let the model grade its own output. Score it on what happened next.

