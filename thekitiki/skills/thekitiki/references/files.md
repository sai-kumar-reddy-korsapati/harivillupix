# The film folder

One film lives in one folder, `films/<name>/`. Each step reads the files before it and writes its own. Nothing important stays only in the chat, so another agent, or the person, can take over at any point.

| File | Written by | Read by |
|---|---|---|
| `brief.json` | `thekitiki` | all |
| `story/` (notes, first drafts) | `story` | `story` |
| `script.txt`, `facts.json` | `story` | `voice-timing`, `blender-world`, `film-review` |
| `voice.wav`, `timing.json` | `voice-timing` | `blender-world`, `film-build` |
| `shots.json`, `world.py` | `blender-world` | `film-build` |
| `sounds.json` (optional) | `film-build` | `film-build` |
| `renders/preview/`, `renders/full/` | `film-build` | `film-build` |
| `rough.mp4`, `final.mp4`, `cover.png` | `film-build` | `film-review`, the person |
| `review.json`, `review/` | `film-review` | the step that has to repair |
| `review/before-1.mp4`, `-2` ... | `film-build`: the reviewed film, kept when a new one takes its name | `film-review` |
| `post.txt` | `story` | the person |

## One clock

Second 0 of the film is the first sample of `voice.wav`. Every time in every file is in **film seconds**. Picture `f000001.png` shows second 0; picture `n` shows second `(n - 1) / fps`. The film ends at `seconds` in `timing.json`, and the last shot ends there too.

## Formats

UTF-8 everywhere. The script is in whatever language and letters the voice will read.

`brief.json`
```json
{"topic": "How a tower crane grows with its building", "language": "English", "seconds": 60,
 "viewer": "somebody who has walked past a building site and wondered",
 "voice": "recording", "size": [1080, 1920], "fps": 24,
 "avoid": ["brand names"], "wish": "the person's own words, uncut"}
```
`voice` is `recording` (the person speaks) or `made` (a speech service). What you took without asking goes into an optional `guessed`, a list of names (`["seconds", "viewer"]`). A skill that is used alone writes this file itself.

`script.txt`: one spoken sentence per line, nothing else. No headings, no directions, no numbers in front.

`facts.json`
```json
{"claims": [{"line": 4, "claim": "The new piece goes in under the cab, not on top.", "verdict": "ok",
             "source": "https://…", "says": "what that page says, in your own words", "checked": "2026-01-31"}]}
```
`verdict` is `ok`, `fixed` (add `"before"`, the old line, and `"after"`, the new one, letter for letter) or `cut` (add `"before"`).

`timing.json`
```json
{"seconds": 62.4,
 "lines": [{"i": 1, "text": "…", "start": 0.2, "end": 1.7, "sure": 0.93,
            "words": [{"word": "…", "start": 0.2, "end": 0.6}]}]}
```
`voice-timing` always writes `words`, each with `start` and `end`; `sure` is optional. `text` is the line of `script.txt`, letter for letter.

`shots.json`: see `references/shot-plan.md` in the `blender-world` skill.

`sounds.json`: see the `film-build` skill.

`post.txt`: three parts, each under its word in capitals on a line of its own: `TITLE`, `CAPTION`, `COVER`. Under `COVER` stand `words:`, `second:` and `why:`.

`review.json`
```json
{"film": "rough.mp4",
 "problems": [{"id": 1, "from": 12.4, "to": 13.0, "where": "lower left", "what": "the hook passes through the wall",
               "bad": "fix", "step": "blender-world", "confirmed": true, "state": "open", "proof": "review/01.png"}]}
```
`bad` is `stop` (do not show the film to anybody), `fix`, or `note`. `step` names the skill that has to repair it. `state` is `open`, `repaired` (proof: the same second afterwards) or `accepted` (the person was told and is fine with it).
