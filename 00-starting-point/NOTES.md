# Starting point — prompts as constants

The honest baseline almost everyone ships:

```python
SUMMARY_PROMPT = """You are an expert reviewer. Summarise: {text}"""

async def summarise(text: str) -> str:
    return await llm(SUMMARY_PROMPT.format(text=text))
```

Two problems, invisible until they bite:

1. **Changing a prompt is a deploy.** A comma tweak = PR + build + rollout.
   So nobody iterates; the prompt ossifies.
2. **"Is the new one better?" is a vibe.** Reword, eyeball three outputs,
   ship. No measurement → no improvement, only change.

The rest of this folder replaces *constant + vibes* with *row + score*:

- prompts become versioned DB rows (01)
- agents fetch the current row at request time, with the constant as
  fallback (02)
- quality is scored from downstream outcomes (03)
- rewrites are A/B tested and the winner is promoted automatically (04–06)
