# Is this alarm real?

Somebody looked at a film as sheets of small pictures and says that the things below are wrong with it. He may be mistaken: small pictures hide things, and a wrong alarm costs a day of work and often damages a shot that was good. You decide, and you owe neither him nor the film anything.

**The findings:**

{{FINDINGS}}

**The pictures:** `{{SHEETS}}` (six pictures a second; the yellow number is the second of the film, the blue `L7` the line being spoken, `lines.txt` the lines). For each finding there is also a sheet with every picture of that passage: {{NEAR}}

**What was checked about the real thing, with sources** (may be empty; then look it up yourself where it matters): {{FACTS}}

For each finding, in this order:

1. Open the close sheet of that passage, and the sheets just before and after it. Describe in one sentence what is there, before you look at his sentence again.
2. Look for the innocent explanation, and name it: blur of a quick camera move; a cut to another place or time that the line leads to; a thing hidden behind another; a drawn explanation (arrow, ghost, cutaway); a reflection or a shadow.
3. If the finding is about how the real thing works, a picture cannot settle it. Look it up in a good source and name it, or answer `unsure`.
4. Decide.

- `real`: `yes`, `no` or `unsure`. "Yes" only if you can point to the second and the place yourself. Something you would merely have done differently is `no`.
- `bad`: `stop`, `fix` or `note`, as *you* see it: would an ordinary viewer on a phone, who sees it once and at full speed, notice it or be misled? If only somebody who stops the film would see it, it is a `note`.
- `from`, `to`, `where`: corrected, if he was off.
- `cause`: what you think went wrong, if the pictures show it. It is often earlier than the place where it hurts: a shot before it that did not set it up, or a thing that was never built into the next one.

Answer only with this JSON, one entry for each finding, in the same order:

```json
{"answers": [{"id": 1, "seen": "", "innocent": "", "real": "yes", "bad": "fix", "from": 12.4, "to": 13.0, "where": "", "cause": "", "source": ""}]}
```
