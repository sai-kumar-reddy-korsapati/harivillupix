# The Kitiki — make 3D explainer films with AI agents

Install all six skills from https://github.com/aisarva-labs/thekitiki. Check my computer, then ask what 3D video to make.

[GitHub](https://github.com/aisarva-labs/thekitiki) · [Interactive walkthrough](https://aisarva.com/thekitiki/)

## First run

On a computer, open a fresh project folder in a coding agent that can read files and run commands. Paste the instruction above. For a developer with Node.js, the alternative installation command is `npx skills add aisarva-labs/thekitiki`. Choose one method.

Install the six sibling folders from skills/ in the project's skills directory. Read skills/thekitiki/SKILL.md. From the thekitiki skill run `python scripts/doctor.py --no-draw` (python3 on macOS or Linux). Explain missing tools and ask before installing them. Offer a test picture to estimate render time. Ask for topic, language and voice. Try “Show me how a borewell is drilled in six seconds.”

The Kitiki, Blender 5, FFmpeg, Python 3.9+ and your own phone recording are free. Agent and speech plans can cost money. A minute may take hours to render with a graphics chip or days on the processor. Mac requires Apple silicon (M1 or newer). Windows and Linux still need hands-on validation. Check people and hands carefully. Views are unpredictable.

## [Tower crane](https://github.com/aisarva-labs/thekitiki/tree/HEAD/examples/tower-crane)

1. Story. “Who put that crane all the way up there?” Check facts.json for why the writer dropped the floor count.
2. Voice. Line 12 puts “jack” at about 47.77 seconds. Check the estimate against voice.wav.
3. 3D. The head rises to clear a space under the cab. Compare the wire model with the finished picture.
4. Edit. Shots 10, 12, 13 and 14 show the new piece waiting, the head balanced, the lift and the insertion. Review the order with a fresh viewer.
5. Post. Choose a cover and caption. Only the person decides when to publish.

## Skills

### [thekitiki](https://github.com/aisarva-labs/thekitiki/tree/HEAD/skills/thekitiki) — Run the film

One folder holds every step. If the script changes, old narration may no longer fit. The agent checks what still matches before it resumes. It waits for your approval on the story, the stills and the rough film. Files: brief.json.

### [story](https://github.com/aisarva-labs/thekitiki/tree/HEAD/skills/story) — Find the next question

The crane needs to grow, but the cab is in the way. Start with that problem. Have a fresh listener retell the script after hearing it once, then ask a different agent for evidence behind each claim. Files: script.txt + facts.json.

### [voice-timing](https://github.com/aisarva-labs/thekitiki/tree/HEAD/skills/voice-timing) — Give every word a time

Record one file per line to make retakes easy. The agent uses pauses and word lengths to estimate timing. A loud sound on “bolts” can betray even a small error, so check that cue by ear. Files: voice.wav + timing.json.

### [blender-world](https://github.com/aisarva-labs/thekitiki/tree/HEAD/skills/blender-world) — Build one moving world

Ask where the jack is at any second of the film. Every shot gets the answer from the same clock. That lets you redraw a close-up without changing where the next wide shot begins. Files: shots.json + world.py.

### [film-build](https://github.com/aisarva-labs/thekitiki/tree/HEAD/skills/film-build) — Assemble a rough cut

Render small first. The agent joins the shots, groups captions around spoken words and balances sound. If only a caption changes, it can reuse the pictures. Watch the full-size cut again for flicker. Files: rough.mp4 + final.mp4.

### [film-review](https://github.com/aisarva-labs/thekitiki/tree/HEAD/skills/film-review) — Prove the fix

Give the cut to someone who never saw the plan. Record the second, the problem and what should happen instead. Compare both versions at that same second, then check the neighbouring shots. Files: review.json.

## Series

[Follow @gurrapu.akhil](https://www.instagram.com/gurrapu.akhil/) for the next steps in Telugu. Five agent roles, computer setup, story and voice, then 3D and review. [Films by The Kitiki](https://www.instagram.com/thekitiki/).

GPL-3.0-or-later. Use and change the kit for paid work too, and share its source under the same licence when passing it on.
