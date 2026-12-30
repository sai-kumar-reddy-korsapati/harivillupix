# The Kitiki

Open-source skills that let a coding agent make 3D explainer videos. Give it a topic. It finds the story, has the facts checked by a second agent, times the voice, builds the world in Blender, watches its own film and repairs it.

Works with Claude Code, Codex, Gemini CLI and other agents that read [Agent Skills](https://agentskills.io).

![Three shots of the example: a tower crane above open concrete floors, the climbing frame that lifts its head while a red piece waits beside it, a small crane in parts inside a lift](examples/tower-crane/strip.jpg)

Three shots of the [example](examples/tower-crane). Everything in them is made by code: no bought models, no picture files, no footage.

## Install

Tell your agent:

> Install The Kitiki skills from github.com/aisarva-labs/thekitiki. Then check whether my computer is ready.

With Node.js (including npm and npx) and Git installed, run this in your project. Select all six skills for your agent.

```sh
npx skills add aisarva-labs/thekitiki
```

Or download the repository and open it in your agent. From the repository root, check your computer with Python 3.9 or newer. On Windows, use `py` in place of `python3`.

```sh
python3 skills/thekitiki/scripts/doctor.py --no-draw
```

Exit 2 with “Everything is there” means the tools are present and drawing was skipped. Exit 1 lists what needs fixing. See [setup](skills/thekitiki/references/setup.md) for other install options. Only run scenes whose Python code you trust, even for a build check.

Then ask for a film:

> Use thekitiki to make a 60-second video about how a tower crane grows with its building.

## Skills

- [`thekitiki`](skills/thekitiki) runs the whole job in order and goes on where it stopped.
- [`story`](skills/story) finds the story inside a topic, writes it, and has it checked by an agent that did not write it.
- [`voice-timing`](skills/voice-timing) takes your recording, or makes one, and finds when every word is said.
- [`blender-world`](skills/blender-world) is the 3D kit: materials, light, cut-open ground, water, camera, one clock for the whole film.
- [`film-build`](skills/film-build) renders, joins, adds captions, sets sound levels.
- [`film-review`](skills/film-review) finds what a stranger would stumble over, names the second, repairs it, proves the repair.

Each skill works by itself. Together they go from topic to story, facts, voice, shots, world, rough film, review, repair and final film. Every step writes files that the next one reads, all in `films/<name>/`, so any step can be redone, replaced, or done by a person.

## Requirements

- Blender 5, ffmpeg and Python 3.9 or newer, on Windows, Mac (M1 or newer) or Linux
- A graphics chip makes it much faster. Without one, frames are drawn on the processor.
- A voice: a recording of your own, or a key for a speech service

## Example

The [tower crane example](examples/tower-crane) includes the script, fact-check notes, narration, timing, Blender code and a still from each of its 21 shots. It has no finished video.

## What to expect

The Kitiki checks the script and timing files and looks for jumps between shots. A person reviews the story, three stills and the rough cut.

## Licence

GPL-3.0-or-later. Use it, change it, make paid work with it. If you pass it on, it stays open.
