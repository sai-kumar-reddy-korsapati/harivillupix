---
name: voice-timing
description: Turns a script and a voice into voice.wav and timing.json - the second at which every line and word is spoken - without a speech model, in any language. Takes the person's own phone recordings (one file per line, or one recording of all), or makes a voice with Google's speech service through the person's own free key. Finds clipping, noise, long silences and lines that are missing or said twice. Use when a narration has to be recorded, made or cut together, when captions, animation or sound effects must hit spoken words, or when a new recording has moved everything.
license: GPL-3.0-or-later
compatibility: Needs Python 3.9 or newer and ffmpeg. Tested on macOS; Windows and Linux are untested. Only speak.py uses the network, with the person's own key.
---

# Voice and timing

Commands start at the repository root. For installed skills, use the installed path to each `scripts/` folder. Keep `films/x` in your working folder and replace `x` with the film name. On Windows use `py` for `python3`.

**In:** `script.txt`, one spoken sentence per line, and a voice.
**Out:** `voice.wav` (whole film, mono; its first sample is second 0 of the film) and `timing.json`.

Everything after this hangs on words, not on typed seconds. So the voice comes before the pictures, and may be changed at any time.

## Which voice

1. **The person's own, by phone.** Offer this first. Nobody else has that voice, it costs nothing, and there is no question of rights. Give them the script as a numbered list and `references/recording.md`.
2. **A made voice**, when they do not want to speak or the language is not theirs.

The manual corrections below assume line 3 contains “crack” at 3.35 seconds. Use the line, word and times from your recording.

**One file per line** (`voice/01.m4a`, `voice/02.m4a` ..., any format a phone makes): the times of the lines are then exact, and a slip costs one line. **One recording of everything** (the only file in `voice/`, any name): sounds more like telling, and the lines are found by their pauses.

```sh
python3 skills/voice-timing/scripts/timing.py films/x                         # either way; prints every line with its seconds, and LOOK: for what may be wrong
python3 skills/voice-timing/scripts/timing.py films/x --line 3 3.05 3.75    # correct a line by hand; its neighbours give way
python3 skills/voice-timing/scripts/timing.py films/x --word 3 crack 3.35    # correct a word; the words around it are shared out again
```

`--gap .28` is the silence between two files, `--shorten .5` cuts long pauses of a single recording, `--level` evens out files of different loudness. `timing.json` always holds, for every line, its `words` with `start`, `end` and `sure`. Put a new recording into `voice/` and run it again: that is the whole change.

## A made voice

Run the dry check first. The second command sends the script to Google and may cost money. Get permission before sending it.

```sh
python3 skills/voice-timing/scripts/speak.py films/x --voice Kore --dry       # shows what would be sent
python3 skills/voice-timing/scripts/speak.py films/x --voice Kore --style "warm, unhurried"
python3 skills/voice-timing/scripts/timing.py films/x
```

It needs `GEMINI_API_KEY` in the environment or in `.env`: the person makes the key at https://aistudio.google.com/apikey and writes it into the file; do not ask for it in the chat. The request follows the page of the service and was tested against a stand-in, **not against the service itself**.

- **The whole script goes in one take.** Made line by line, the voice begins anew each time and the film sounds chopped (seen).
- **`--style` is a mood in a few words and holds no word of the script.** The voice sometimes speaks the direction aloud (seen), and then it must be recognisable. The script refuses shared words. Try it empty first.
- **Listen to the whole take** before the timing, or let the person listen. `timing.py` can flag a missing sentence. It cannot check the words.
- Three takes with the same settings differ. Make three and choose, rather than polishing the style.

**Tell the person before the first call:** on the free tier the service may use the text and the sound to improve its products, and people may read them; so nothing private in the script. Free tiers have their own rules about paid work, countries and age, and they change: read https://aistudio.google.com/docs/terms with them when the film earns money.

**Whose voice.** Clone only your own voice, or one whose owner agreed in writing. Say publicly that a voice is made, in the post or with the switch the app has for it.

## How sure the times are

`timing.py` compares the pauses in the sound with the length each word should take, and finds the most likely reading as a whole. No speech model: it knows how long, not what.

Check word times by ear before using them for animation.

- `sure` of a line: how clearly this reading beats all others. Under 0.8 listen there. From separate files it is 1.
- `sure` of a word is a confidence estimate. Use `--word` to correct a cue.
- Chinese and Japanese are timed sign by sign; Thai, Khmer and Lao only between spaces.
- Letters read one by one (GPS), long numbers and foreign names are the usual cause of an error inside a line. Write numbers as words.

## What LOOK: means

- **a line missing, a line said twice:** check the line count when several neighbouring lines are uncertain.
- **a line far too short or too long for its text:** words left out, or a wrong place.
- **pauses and words fit badly:** another text, or another order.
- **clipped:** record again; it cannot be repaired.
- **noisy:** the voice is less than 30 dB above the quiet. Listen for background noise before keeping the take.
- **seconds of silence:** `--shorten .5`, or keep it when it is meant.

Then listen once to the whole `voice.wav` with the printed list in front of you. That minute saves drawing everything twice.
