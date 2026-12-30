---
name: thekitiki
description: Makes a whole upright 3D explainer film from a topic, in any language, on the person's own Windows, Mac or Linux computer - runs story, fact check, voice, 3D world, rough film, review, repair and final film in order, goes on where it stopped, and stops for the person's yes at three points. Also sets everything up - checks the computer, names what is missing and the command for it, says what it costs and how long it takes, makes a first small film. Use when someone wants an explainer video, reel or short about a topic, wants to go on with a film they began, asks where their film stands, or asks whether their computer is ready and what it costs.
license: GPL-3.0-or-later
compatibility: Needs Python 3.9+, Blender 5 (made with 5.2) and ffmpeg; scripts/doctor.py checks them. Works with the skills story, voice-timing, blender-world, film-build and film-review beside it. Made on macOS; Windows and Linux are not tested by hand yet.
---

# The Kitiki

Commands start at the repository root. For installed skills, use the installed path to each `scripts/` folder. Keep `films/x` in your working folder and replace `x` with the film name. On Windows use `py` for `python3`.

**In:** a topic. **Out:** `films/x/final.mp4`, `cover.png`, `post.txt`, and every file in between.

You lead; the five other skills do the work. Everything passes through the film folder (`references/files.md`), so any agent, or the person, can take over at any step.

## Which question is it?

| The person | Do |
|---|---|
| has never done this, asks about the computer or the cost | `python3 skills/thekitiki/scripts/doctor.py --no-draw`, then `references/computer-and-cost.md`: its last part says how to answer. Exit 2 means the tools are present but drawing was skipped. Offer the test picture |
| wants a film | run the doctor once per computer. With permission, omit `--no-draw` to measure render time. Then follow the steps below |
| comes back to a film | `python3 skills/thekitiki/scripts/status.py films/x`, go on with the step it names |
| wants only one part | that skill alone |

`references/setup.md` has the commands for every system. Ask before you install anything.

## Start of a film

Ask at most two things in one message, and offer the defaults so that "yes" is an answer:

1. **Topic**, if there is none yet, and in which language.
2. **Voice:** "Will you speak it yourself (free, a phone is enough), or shall a speech service?"

Take the rest without asking, and say what you took: 60 seconds, a viewer who knows nothing of the subject, 1080x1920, 24 pictures a second. Write `films/x/brief.json`; put the person's words uncut into `wish` and the names of what you took without asking into `guessed`. Share the doctor’s estimate if measured. If that is days, offer 15 to 20 seconds instead of 60.

## Order of work

| | Step | Skill | Goes on when |
|---|---|---|---|
| 1 | script, heard by a stranger, facts checked | `story` | `check_script.py` reports no problems |
| **A** | **The person says yes to the story** | | |
| 2 | voice and its times | `voice-timing` | `timing.json` fits `script.txt` |
| 3 | shot list, then the world in plain shapes, then finished | `blender-world` | for Blender scenes, `plan.py` and `joints` report no problems |
| **B** | **Three still pictures at full size: the first, the most important, the last** | `blender-world` | the person says yes |
| 4 | rough film with voice, words and sound | `film-build` | it plays from start to end |
| 5 | review of the rough film | `film-review` | nothing with `stop` or `fix` is open |
| **C** | **The person watches the rough film** | | |
| 6 | final film, reviewed once more | `film-build`, `film-review` | its own pictures were looked at |
| 7 | title, caption, cover words and the second of the cover | `story` | |
| 8 | cover picture at that second | `film-build` | |

`status.py` knows this order and checks what fits what: a script changed after the voice, shots that end before the film does, a review older than its film. Run it after every step and whenever you start again.

**A, B and C are the only stops, and they are real ones.** Show the thing itself, say what you are unsure of, and ask one question. After a yes: `python3 skills/thekitiki/scripts/status.py films/x --yes story` (`stills`, `rough`). A change reopens approval. Once a rough film exists, earlier stills approval stands. Review later scene changes in the rough film. If nobody is there to answer, do what does not depend on the answer, then stop and say so. Never write down a yes that nobody gave.

They stand where a "no" is cheap. Before A a line costs nothing; after it a new voice, new times and new pictures. B stands before hours of drawing, C before the longest ones.

## Checks by somebody else

Whoever made a thing sees what they meant. So the listening, the fact check and the film review go to a **fresh agent**: one that gets the prompt file of that skill and the thing itself, not your reasons, your plan or your doubts.

- If your tool can start agents, start one with that prompt as its whole message. One that inherits this conversation is not fresh.
- If it cannot, ask the person to open a new session in this folder and to say: "Follow this file", with the path of the filled-in prompt.
- If neither is possible, check it yourself, last, and say in your report: "Nobody else has looked at this."

Two agents never write into the same file at the same time.

## Long drawings

Name the hours before you start and ask that the computer stays awake and plugged in. Start it in the background, look at the first ten pictures, then leave it. After a stop, the same command goes on with the missing pictures. Run one drawing at a time. Without a graphics chip `python3 skills/film-build/scripts/film.py rough films/x --engine cycles --samples 4` is what the doctor's estimate stands for.

## What a person decides better

- whether the topic matters to anybody they know, and whether the story is theirs to tell;
- whether a joke, a word or a picture is wrong for their viewers;
- whether something is "off" before anybody can say what: take it seriously and look for the cause at that second;
- whether it is good enough to show. Publishing is theirs alone.

You decide the rest. Do not hand them choices of samples, lenses or file names.

## The report

After every stop and at the end, five lines at most: what is there (path), what was checked and by whom, what was **not** checked, what you are least sure of, what comes next and how long it takes. "The script ran" is not "I looked at it". A film that has an open `stop` in `review.json` is not finished, whatever its file is called.

## It is good when

- `status.py` says "Finished", and its three answers came from a person;
- you have looked at pictures from the *final* file, not only from the rough one;
- the person could go on without you: everything is in the folder.

Nobody can promise views, and these skills do not. Report what the checks covered.
