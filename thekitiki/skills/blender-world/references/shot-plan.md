# Shot list

One `shots.json` beside the scene file. `python3 skills/blender-world/scripts/plan.py films/x/shots.json` checks it; `run_scene` and `joints` read it.

## Fields

| Field | Meaning |
|---|---|
| `fps`, `size` | 24 and `[1080, 1920]` |
| `scene` | the scene file; one for the whole film is the normal case. A shot may name its own |
| `clip`, `clip_from` | in a shot that is not drawn: a film, a still or a folder of pictures, relative to this file, and the second at which it starts there. film-build puts it in; `run_scene` and `joints` have nothing to draw for it |
| `timing` | the voice lines, default `timing.json` |
| `start`, `end` | film seconds on whole frames; shots follow each other without a gap |
| `shows` | what a viewer without sound sees, first frame to last: which object, how big, where in the picture, what moves it, how it stands at the end. Good enough that a stranger builds the same thing |
| `camera` | where it starts, where it goes, what stays in the middle |
| `events` | what happens, each on the word that names it (`line`, `word`, `what`). Repeated words warn and use the first match unless you set `"occurrence": 2` for the second. Use `at` for an explicit film second |
| `waits_for` | the question in the viewer's head when the shot ends |
| `joins` | `"runs on"`: same camera move, same state as the shot before; the joint check judges it. `"cut"`: it does not |

`timing.json`: `{"lines": [{"i": 1, "text": "...", "start": 0.2, "end": 1.7, "words": [{"word": "...", "start": 0.2}]}]}`, in film seconds. `words` is optional; without it a word's time is taken from its place in the text, which can be a quarter of a second off.

## What makes a list good

- **`waits_for` is the test.** "Nothing" means the shot only illustrates a sentence. Best is a question that the next shot answers and replaces by another.
- **An event is physical and lands on its word.** The drill breaks into the crack on "crack". "We see the drill" is no event. The checker complains when nothing happens for 3 seconds; the 3 is our habit, not a law.
- **One place, one event, one world.** A film we built from a separate little model per scene had to be made again: wall, valley and gates looked like parts from different boxes. Cuts are free: films with none and films with dozens have both worked for us.
- **What was built stays.** The last picture holds everything that happened.
- **Trouble is seen before its cure.**
- **Read each line against its picture** for *not, nothing, dark, silent, alone, empty*.
- **The cut-open thing stands in a real place.** Write down what is behind it.
- **Say who does it.** Hands, machine, water, weight. Things do not move by themselves.

## Example: three shots, one move

Copy this skill’s `examples/borewell.py` to `films/x/world.py`. Save both files below beside it.

`timing.json`
```json
{"seconds": 6, "lines": [
  {"i": 1, "text": "All morning, only soil and sand.", "start": 0.2, "end": 1.7},
  {"i": 2, "text": "Then rock, and the drill slows down.", "start": 1.8, "end": 3.0},
  {"i": 3, "text": "Then a crack.", "start": 3.05, "end": 3.75,
   "words": [{"word": "Then", "start": 3.05}, {"word": "a", "start": 3.25}, {"word": "crack.", "start": 3.35}]},
  {"i": 4, "text": "Old rain stands in it, and it climbs the pipe by itself.", "start": 3.95, "end": 5.9}
]}
```

`shots.json`
```json
{
  "fps": 24, "size": [1080, 1920], "timing": "timing.json", "scene": "world.py",
  "shots": [
    {"id": "s01", "start": 0.0, "end": 2.0, "joins": "cut",
     "shows": "Red earth cut open like a cake, a drilling rig on top. An orange pipe turns in the middle of the picture and sinks from 1.4 m to 4.4 m: dark topsoil, red earth, yellow sand. Crumbs fly out at the lip of the hole.",
     "camera": "Starts level with the ground, 10 m away, rig above and earth below; sinks with the bit, which stays in the middle.",
     "events": [{"line": 1, "word": "soil", "what": "the bit leaves the dark layer and bites into red"},
                {"line": 2, "word": "rock", "what": "the bit reaches the stone and at once goes slower"}],
     "waits_for": "Is there anything below but stone?"},
    {"id": "s02", "start": 2.0, "end": 4.0, "joins": "runs on",
     "shows": "The bit grinds through grey rock towards a sloping crack that shines blue-green on both sides of the hole. It breaks in, sinks a last hand's breadth and stops.",
     "camera": "The same move goes on, down and closer, 7 m away; the crack rises into the picture before the bit is there.",
     "events": [{"line": 2, "word": "slows", "what": "the bit is seen to crawl, the crack comes into view"},
                {"line": 3, "word": "crack", "what": "the bit breaks into the crack, water starts to run towards the pipe"}],
     "waits_for": "Will the water come up, or only stand there?"},
    {"id": "s03", "start": 4.0, "end": 6.0, "joins": "runs on",
     "shows": "The drill stands still. Water runs in from both sides along the crack and climbs inside the open half of the pipe, fast at first, then slower, two metres high.",
     "camera": "Drifts a little to the left and up with the water, never stops.",
     "events": [{"line": 4, "word": "climbs", "what": "the water in the pipe passes the crack and goes on up"}],
     "waits_for": "How far up does it come by itself?"}
  ]
}
```

In the scene file the whole film hangs on one of these words:

```python
now = story(spoken(ctx, 3, "crack"))     # depth, turns and water level are functions built around that second
```

A new recording moves "crack", and drill, water and camera move with it.
