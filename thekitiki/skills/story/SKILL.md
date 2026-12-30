---
name: story
description: Turns a topic, a field or a question into the spoken script of an explainer video of 30 to 90 seconds, in any language - finds what happens to somebody inside the subject, writes it, has it heard once by a stranger and fact-checked on the web by an agent that did not write it. Leaves script.txt and facts.json, and for the finished film title, caption and cover words. Use when someone wants a script, voice-over, narration, hook or story for a reel, short or explainer, wants an existing script checked, has only a vague idea for a video, or wants to learn from another video without copying it.
license: GPL-3.0-or-later
compatibility: Needs web access for the fact check, a way to start a fresh agent or session, and Python 3.9 or newer (standard library only) for the checking script.
---

# Story

Commands start at the repository root. For installed skills, use the installed path to each `scripts/` folder. Keep `films/x` in your working folder and replace `x` with the film name. On Windows use `py` for `python3`.

**In:** `brief.json` (topic, language, seconds, viewer, avoid, wish), or just a sentence from the person.
**Out:** `script.txt`, one spoken sentence per line; `facts.json`, every claim with the page it rests on; at the end `post.txt`.

A subject is not a story. "How a tower crane grows" is a subject. The explanation is what somebody in the film needs in order to get what they want, and it comes when they need it.

## Who does what

| Step | Who | Must not see |
|---|---|---|
| seed, write, repair | the writer (you) | the words of somebody else's film |
| hear it once | a fresh agent | topic, brief, facts, your reasons |
| check the facts | another fresh agent with web access | your reasons; it gets your links, marked as possibly wrong |
| yes | the person | |

Start a fresh agent for each check; if your tool has none, open a new session with the prompt file. Fill the marked places (`<<<...>>>`) with the text itself, not with a path into the film folder: an agent that can open the folder reads the rest too. If you can start neither, do the check yourself last, and tell the person that nobody else has looked.

## Order of work

Working files go into `films/x/story/`. Only the contract files stand beside it.

1. **Brief.** Topic, language, seconds, who watches. Ask only for what you cannot guess sensibly; write down what you guessed. With a field or a question instead of a topic, step 2 finds the topic.
2. **Seed**, `prompts/seed.md`. Before any research, so that the story is not a summary of the first page you found. Keep the three best in `story/seeds.md`.
3. **Does it stand?** For the best seed, look up what has to be true for it (`needs`). Facts with links into `story/notes.md`, without your reasons or plans, because the checker will read it. If the turn of the story is false, take the next seed; do not bend the fact. If it is true only within a limit, tell the limited version from the start and look whether it still carries.
4. **Write**, `prompts/write.md`, directly in the language of the film. A script translated from English sounds translated. Then `python3 skills/story/scripts/check_script.py films/x --no-facts`.
5. **Hear it once**, `prompts/listen-once.md`, fresh agent. Compare its retelling with your one-sentence story. Where it got lost, the line is at fault, not the listener. Repair only those lines. If you moved or replaced more than about three, a *new* fresh agent hears the new version, up to three times in all. After the last hearing change single words only; if you did more, tell the person that the final version has not been heard.
6. **Check the facts**, `prompts/check-facts.md`, fresh agent. It returns `facts.json` and the lines it had to change. Put them in, run `python3 skills/story/scripts/check_script.py films/x`, then, if it passes, copy the fact-checked `script.txt` to `story/checked.txt`. Keep its list of weak pages in `story/weak.md` for step 8.
7. **Smooth.** Read it aloud once more, the corrected lines above all: no listener has heard them. In the example here a true correction said that the "load" is now shared, about a thing just called heavy, and the next listener thought of weight. If you change a line now, `python3 skills/story/scripts/check_script.py films/x --since films/x/story/checked.txt --renumber` shows what changed and moves the line numbers in `facts.json` along; only those lines go through `prompts/check-changes.md`. Then renew `story/checked.txt`.
8. **The person says yes.** Show the script, its length, what the checker changed, what no source was found for. No voice before that: a changed line costs nothing now, and a new voice, new times and new pictures later. If nobody can answer, stop here and say so.
9. **After the film is finished:** `prompts/post.md` leaves `post.txt`.

**A choice between two whole drafts:** `prompts/blind-pair.md`. Only for finished drafts, never for topics; `references/evidence.md` says how little such a judge knows.

**An existing script to check:** steps 5 to 8.

## The checking script

From the downloaded repository, check the crane example either way. For a new film, use a previous recording of the same voice.

```sh
python3 skills/story/scripts/check_script.py examples/tower-crane --timing examples/tower-crane/timing.json   # pace measured on the same voice
python3 skills/story/scripts/check_script.py examples/tower-crane --wps 3.18                            # or given
```

Aim within a tenth of the wished seconds; the script refuses at 15 %. Without a pace it guesses 2.5 words a second and says so. Speakers differ, and languages differ far more: count one minute of the real voice, or have it read three lines, before you trust a length. It reports lines too long for one breath, headings and directions, claims without a page, and corrections that never reached the script. In `facts.json` a `fixed` claim also carries `"after"`, the new line letter for letter, so that this can be seen. The lines without any claim are listed for you: each must state nothing about the real world.

It cannot tell whether a source says what the claim says. Open two of the links yourself.

## Learning from another film

When the person shows you a film they like:

- **You may take** the question it answers, the order in which tension rises and falls, what its first picture does (something falls, somebody is stuck). Write these down as three plain sentences without a word from the film; only they go to the writer.
- **Never** its sentences, also not translated or reworded one by one, its pictures, its example, its running joke.
- **Keep its transcript away from the writer.** A writer who has read it repeats it without noticing. If you have read it yourself, give the three sentences to a fresh agent and let that one write.
- Afterwards: `python3 skills/story/scripts/check_script.py films/x --against their-text.txt` shows runs of six or more shared words. Any run that is not a plain name or a fixed expression is rewritten. It cannot see a translation or a retold scene; for that, ask a fresh agent whether the second is the first in other words.

`examples/gas-cylinder/` is one whole run, in Hindi, found from nothing but "things in an Indian kitchen": script, facts, pictures, and in `about.md` what each agent said.

## It is good when

- the stranger's retelling holds your one-sentence story, in the right order, with the reason why;
- no line in the middle can be covered without the next one hanging in the air;
- the checking script reports no problem, and you know why each line without a claim has none;
- a person has said yes.

## What we know, and what nobody knows

`references/evidence.md`: what we counted on our own films about subjects, openings and wording, with the size of every test, and the long list of things that made no difference. Read it before you promise anything or turn a habit into a rule. The orders and prompts here come from work, not from a proof: we have not shown that a film made with them is watched more.
