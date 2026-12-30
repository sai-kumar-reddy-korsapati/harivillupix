---
name: film-build
description: Turns the shots of an upright explainer video into a finished file - draws every shot with Blender and goes on where it stopped, draws only what changed, joins shots or clips with the voice, sets captions that follow the voice in any script (Hindi, Arabic, Thai, Chinese ...), places sound effects on spoken words, brings the loudness to -14 LUFS and checks the file. Use when a shot list, a scene or finished pictures and a voice have to become rough.mp4, final.mp4 or a cover, when captions come out as broken letters, when a render was stopped, or when a joined film is black, silent, too quiet or refused at upload.
license: GPL-3.0-or-later
compatibility: Needs Python 3.9 or newer, ffmpeg with libx264, and Blender 5. Drawing shots needs the skill blender-world in the folder beside this one. Captions in Indic, Arabic, Thai and similar scripts need Chrome, Edge, Chromium or Brave. Tested on macOS; Windows and Linux are untested. No network.
---

# Film build

Only build films whose Python code you trust. The preflight runs scene code with your account’s permissions.

Commands start at the repository root. For installed skills, use the installed path to each `scripts/` folder. Keep `films/x` in your working folder and replace `x` with the film name. On Windows use `py` for `python3`.

**In:** `shots.json`, a scene or existing pictures, `voice.wav`, `timing.json`, and `sounds.json` if you want effects.
**Out:** `rough.mp4` (half size), `final.mp4` (full size), `cover.png`.

```sh
python3 skills/film-build/scripts/film.py rough films/x             # draws, joins, checks
python3 skills/film-build/scripts/film.py final films/x
python3 skills/film-build/scripts/film.py cover films/x --at 2.4   # the picture at a film second, drawn if it is not there yet
python3 skills/film-build/scripts/film.py status films/x            # what is drawn, what changed, how much disk
python3 skills/film-build/scripts/film.py clean films/x             # recorded preview outputs and saved frames. --all includes full shots
```

## Order of work

1. For Blender scenes run `plan.py` and `joints` as shown in `blender-world`. Skip both for films made entirely from clips or numbered pictures.
2. `rough`. It builds each Blender scene first, so a broken scene shows before the drawing starts. It prints seconds a picture and the time to go; tell the person that time when it is long, and run it in the background.
3. **Look at the rough film**, not at the report: one picture every half second on a sheet, and every caption once. Then the review by a fresh agent (`film-review`), then repairs, then `rough` again: only the shots whose pictures would change are drawn.
4. The person says yes to the rough film.
5. `final`, `cover`. Open pictures of the final file from every shot. The final is a new drawing: a surface can flicker there that was calm at half size.

Stop it whenever you like; the same command goes on, to the picture. A computer that sleeps stops drawing, so switch that off for a long run.

## What is drawn again

A changed file is not yet a changed shot. When the scene file, the kit, the timing or a texture changed, `film.py` builds the shots without drawing and compares everything Blender knows of them: meshes, surfaces, lights, camera, every keyframe. Only shots that differ are drawn. So one `world.py` for the whole film costs nothing: a crack moved in second 40 leaves the shots before it alone, if state is a function of film seconds.

- `--redraw s02` when a change is not seen: movement by Python handlers.
- `--samples`, `--engine`, `--threads` are remembered for the film; a new `--samples` draws every shot again.
- Captions, sounds, music and voice loudness never draw anything: only the last minute of work is done again.

## Disk

| One minute at 24 pictures a second, 1080x1920 | |
|---|---|
| as PNG | about 2.4 GB (measured 1.7 MB a picture; grain and leaves make it more) |
| as finished shots, what `film.py` keeps | about 0.2 GB |

Each finished shot goes into a nearly lossless file (`renders/full/s02.mp4`, CRF 10). The Kitiki then removes the frames it drew. So the disk needs room for the pictures of the longest shot only, and a restart still loses nothing. `--keep-pictures` keeps them. Use `clean` for recorded outputs only. Unrecorded files, including older renders and imported pictures, stay in place.

## Pictures made elsewhere

Give a shot in `shots.json` a `"clip"`: a film, a still, or a folder of pictures, relative to the film folder; `"clip_from": 3.5` starts later in the film. It is filled to the frame, cut to the length of the shot, and its last picture is held when it is too short. For numbered pictures, set `clip` to the folder for that shot. Use zero-padded names in playback order. This four-second example also needs `clips/opening.mp4`, `voice.wav` and a four-second `timing.json`:

```json
{"fps": 24, "size": [1080, 1920], "shots": [{"id": "s01", "start": 0, "end": 4, "clip": "clips/opening.mp4"}]}
```

For a clip that already has captions, use `--no-captions`. The last shot must end where the voice ends (`seconds` in `timing.json`); the script says the number when it does not.

## Captions

Two or three words at a time, on the seconds of the words, never across a comma or a line. `--no-captions` leaves them out. `python3 skills/film-build/scripts/captions.py films/x --sheet` draws all of them on one sheet: read it once, letter by letter, in every new language.

Blender 5.2 cannot do this: neither its sequencer nor its text objects join Telugu, Hindi, Arabic or Tamil letters, although the fonts are there (we tried both; the vowel signs stand beside their letters, Arabic runs from left to right). So the browser of the computer sets the letters, without a window, with the Noto fonts out of Blender. If there is no browser, Blender draws Latin, Greek, Cyrillic, Chinese, Japanese and Korean, and the script says so for the others.

**Where buttons are.** The short-video apps lay their own text and buttons over the film. On 1080x1920 keep free: **top 288, bottom 672, right 192, left 65 pixels**. Captions stand in x 195 to 885, their foot at y 1236. Nothing that must be read or understood belongs outside that area, also in the scene and on the cover. The numbers are the apps' own for advertising; for ordinary posts they are on the safe side.

## Sound

`sounds.json` hangs effects on words, so that a new voice moves them too:

```json
{"effects": [
   {"sound": "engine", "from": 0, "to": 3.6, "gain": -16},
   {"sound": "crack", "line": 3, "word": "crack"},
   {"sound": "whoosh", "line": 4, "word": "climbs", "shift": -0.4, "gain": -10},
   {"sound": "sounds/door.wav", "at": 12.4}],
 "music": {"file": "music.mp3", "gain": -10, "under_voice": -8, "from": 0, "to": 58}}
```

- `gain` is against the loudness of the voice: 0 is as loud as the voice. Left out, a blow is -5, a lasting sound -18, music -10 and 8 lower while somebody speaks.
- `python3 skills/film-build/scripts/sounds.py list` shows the 22 built-in sounds; `python3 skills/film-build/scripts/sounds.py make thud wind --seconds 8` writes them as files to listen to. They are calculated, not recorded, and free to use anywhere. Other files must have a licence that allows it; note the source beside them.
- Put a sound only on something that is seen to happen. The effect belongs on the picture of the blow, so when the picture hits later than the word, use `shift`.

The mix ends at -14 LUFS with true peaks under -1 dB, measured on the finished file and printed.

## What it checks in the finished file

Number of pictures, length against the voice, black pictures (each joint above all), H.264 High, yuv420p with bt709 tags, constant rate, 48 kHz stereo AAC, index at the front, loudness and peak. With a fault the file is called `faulty-...`, and the last good one stays. When `review.json` speaks of the film that is being replaced, that film is kept as `review/before-1.mp4`, `-2` and so on, for the comparison. It does not see what is *in* the picture: that is your work and the reviewer's.
