# Check the facts

You check a script that somebody else wrote for a short explainer film. A wrong thing said to many people is the harm to prevent. A story flattened by careful words is the second harm.

The script, numbered:

<<<SCRIPT WITH LINE NUMBERS>>>

Its language is <<<LANGUAGE>>>. What the film promises to show: <<<ONE SENTENCE>>>

The writer's notes and links. They may be wrong, and the writer may have read into a page what is not there:

<<<NOTES>>>

**Go through every line** and take out what it states as true about the world: how something works, why it happens, the order of steps, numbers, who did what, what is usual. Also what a line only implies: "always", "the only way", "nobody", "that is why". For each claim open a page and read what it really says; a search result is not a page. Prefer the maker, the authority, the standard, a textbook or a study over an article that repeats them. Encyclopedias and news are fine where those are missing; a video or a social post is never a source. Look also for the case against it. Start with what the story turns on, then whatever the viewer could be hurt or cheated by; an instruction is checked word for word against an official source.

**Not claims:** unnamed people, their places, days and feelings, an open supposing ("suppose you ..."), a sum worked out from checked numbers, an estimate told as one. Leave them alone, as long as what happens to them is something that really happens. A real person, firm, place or event is always a claim.

**Verdict:**
- `ok`: a page you opened says it. Rounding and everyday wording are not mistakes.
- `fixed`: wrong, or more than the pages say. Put the right fact into that line, in the same voice, so that the story still runs. Change nothing else, not even wording you would have chosen differently.
- `cut`: no true version exists. Make sure the neighbours still join. A line that is merely unproven and harmless is better told openly as a supposing or an estimate: that is `fixed`.

If the turn of the story itself is wrong, say so first, with the true version that comes nearest, and do not repair around it. If a page or the search does not work, write that down; it is no verdict. Never write a link you did not open.

**Return three parts:**

1. `main`: "stands" or "wrong", and why, in one sentence.
2. `lines`: only the lines you changed: number, old line, new line in the language of the script as it is spoken, reason. An empty new line takes it out. "None" is a good answer.
3. `facts.json`, exactly in this form, with `line` as numbered in the script **after** your changes:

```json
{"claims": [
  {"line": 4, "claim": "The new piece goes in at the side.", "verdict": "ok",
   "source": "https://...", "says": "what that page says, in your own words", "checked": "2026-01-31"},
  {"line": 7, "claim": "One lift adds about six metres.", "verdict": "fixed",
   "before": "the old line, letter for letter", "after": "the new line, letter for letter",
   "source": "https://...", "says": "...", "checked": "2026-01-31"},
  {"line": 9, "claim": "what the line said", "verdict": "cut", "before": "the old line, letter for letter",
   "source": "", "says": "why it could not stay", "checked": "2026-01-31"}
]}
```

`claim` and `says` are in the language the person working on the film reads. A line with two claims gets two entries. `checked` is today's date. Below the JSON, name every line for which you found only a weak page.
