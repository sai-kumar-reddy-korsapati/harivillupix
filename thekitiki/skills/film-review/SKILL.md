---
name: film-review
description: Reviews a rough or finished video, finds what a stranger would stumble over, names the second and the place, has it repaired and proves the repair at that same second. Lays the whole film out as sheets of pictures with their seconds, checks by machine for one-frame pops, black, dark, frozen and repeated stretches, missing sound, a voice out of step, loudness and length, and brings prompts for a fresh viewer, for testing an alarm and for a blind before-and-after. Use when a video is rendered or cut and before anybody says it is done, when someone asks what is wrong with a film, or when a person says at which second something bothers them.
license: GPL-3.0-or-later
compatibility: Needs ffmpeg and Python 3.9 or newer, and numpy, which it takes from Blender when Python has none. Made and tested on macOS; Windows and Linux are untested. No network.
---

# Film review

Commands start at the repository root. For installed skills, use the installed path to each `scripts/` folder. Keep `films/x` in your working folder and replace `x` with the film name. On Windows use `py` for `python3`.

**In:** a film, any film. Better with `timing.json` (which line is spoken when) and `voice.wav` beside it.
**Out:** `review.json` (every fault: second, place, state, proof) and the folder `review/`.

Whoever made the film cannot do this review: he sees what he meant. And code that ran says nothing about what the pictures show.

## Order of work

1. **Machine.** `python3 skills/film-review/scripts/look.py films/x/rough.mp4` writes `review/checks.json` and the sheets. Exit 3 means it found something to inspect. For every finding with `"confirmed": false`, open the passage (below) and decide. What each check knows, its limit, and its known false alarms: `references/checks.md`.
2. **A fresh viewer.** Start a fresh agent with `prompts/stranger.md`, its place filled in, and nothing else: no script, no plan, no word about what you worry about. If your tool has no second agent, open a new session with that file. If the agent says that it did not see every sheet, send it back.
3. **Test the alarm.** Give each `stop` and `fix` to another fresh agent with `prompts/confirm.md`, close sheets of the passage, and the claims of `facts.json` that touch it. A `note` you check yourself on a close sheet. What comes back as `no` is dropped; `unsure` you look at yourself. For a claim about how the world works, a picture proves nothing: it needs a source.
4. **Write `review.json`**, then repair, `stop` first. Each fault goes to the skill that made it (`step`): wrong or unclear words `story`; voice, word times `voice-timing`; things, order, camera, light `blender-world`; joining, sound, captions, black or missing pictures `film-build`. Give that step the fault, the second and the place, not a cure you have not thought through. **Keep the old film** as `review/before-1.mp4` before you build the new one.
5. **Compare at that second.** Draw a pair, and give it to a fresh agent with `prompts/compare.md`. Repaired means: the new one is free of *that* fault and nothing new is broken. Different is not repaired.
6. **At most three rounds on one fault.** Then change the shot: another camera, another way to show the line, or a shorter shot. (A working rule of ours, not a measured one.)
7. **Again from 1 on the new film**, because a repair breaks neighbours. Stop when `python3 skills/film-review/scripts/status.py films/x/review.json` shows nothing but notes, and tell the person those. If you were asked only for a review, stop after step 4.

```sh
python3 skills/film-review/scripts/look.py films/x/rough.mp4                                  # whole film: 6 pictures a second, 1 second in a row, 4 on a sheet
python3 skills/film-review/scripts/look.py films/x/rough.mp4 --from 2 --to 3                # every picture of a passage
python3 skills/film-review/scripts/look.py films/x/rough.mp4 --from 2 --to 3 --save films/x/review/01.png                 # the proof for review.json
python3 skills/film-review/scripts/look.py films/x/rough.mp4 --pair films/x/review/before-1.mp4 --from 2 --to 3           # old and new as A and B; the key is in a file beside it
```

On a sheet the yellow number is the film second, the blue `L7` the line being spoken; `review/sheets/lines.txt` has the words. One sheet is about 1224 x 1504 pixels, so that a model reads it without shrinking it. A film of 86 seconds makes 22 sheets.

Where that Python has no numpy, the script runs itself inside Blender; the output is the same. `--save` is read from the folder you stand in; `proof` in `review.json` from the folder of the film. A passage longer than 24 pictures becomes several sheets; with `--save` it is thinned to fit one, and the script says so.

## review.json

```json
{"film": "rough.mp4",
 "problems": [{"id": 1, "from": 12.4, "to": 13.0, "where": "lower left", "what": "the hook passes through the wall",
               "bad": "fix", "step": "blender-world", "confirmed": true, "state": "open", "proof": "review/01.png"}]}
```

- `bad`: `stop` (do not show the film to anybody), `fix`, `note`.
- `state`: `open`; `repaired`, with a proof drawn from the *new* film at the same seconds; `accepted`, when the person was told and is fine with it. An agent never sets `accepted` by itself.
- `confirmed`: somebody other than the finder saw it on a close sheet, or it was measured.
- A dropped alarm leaves the list. A fault that came back keeps its number.
- `status.py` refuses a `repaired` without proof, and a proof older than the film: after each new build draw the proofs again and look at them.

## With a person

They say three things, in any words: **when, what is wrong, what they want instead.** "Around 40 the bucket thing is weird, I can't see it" is enough.

1. Draw the passage, two seconds more on either side, and find it yourself. The second they name may be off.
2. Write it into `review.json` in their sense, `"confirmed": true`: what bothers the person is a fault, even if you do not see it. Their wish goes into `what`: "… ; wanted: closer".
3. Ask back only if the pictures leave two readings that lead to different repairs. Then show the sheet and ask one question. Never ask for a second you can find.
4. Show before and after at that second, as pictures, and say in one line what changed. If you did something else than they asked, say so first.
5. Their word on one shot is about that shot. Do not turn it into a rule for the rest.

At the end tell them what is repaired, what is still open or a `note`, and what nobody looked at. If your reviewer cannot hear, that includes how the voice sounds, whether the words are said right, and whether the sounds fit: ask the person to listen once.

## What this review can and cannot do

- **The machine is a floor.** On one of our finished films its only finding was a false alarm. That film shows a roof terrace that vanishes at a cut, a step three seconds after the words for it, and a caption that jumps for one picture.
- **A fresh viewer finds more, not all, and not the same each time.** Three viewers read the sheets of that film. Every fault they named was really there when we looked, but the first two missed the late step. The third found it, after we had changed the prompt to go statement by statement. For a film that matters, use two viewers.
- **Agent reviewers find defects, not hits.** Asked which of two of our own films people had watched more, they were right 55 times in 100, which is a coin. They passed three of four cuts that the maker then rejected. So a clean review means "nothing broken was found", never "this will do well" or "you will like it".
- **They also see faults that are not there.** Hence step 3.
- **A comparison that asks the wrong question is worthless.** One automatic repair of ours ran 99 minutes and changed nothing, because the versions were judged against the plan instead of the fault.
- Sheets show six pictures a second. What lasts one picture only the machine sees; jerky movement is best judged by a person who plays the film.
