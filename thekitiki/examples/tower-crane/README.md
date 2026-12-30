# Example: the tower crane that grows with its building

A 74.75-second explainer in 21 shots. Blender builds the crane, the tower and the city from Python using the `blender-world` skill. The folder includes the shot list, voice timings and narration.

Run these from this folder with trusted scene code only. On Windows use `py` for `python3`.

```sh
python3 ../../skills/blender-world/scripts/plan.py shots.json
python3 ../../skills/blender-world/scripts/launch.py run_scene shots.json --shot s13 --frames 1,98
python3 ../../skills/blender-world/scripts/launch.py run_scene shots.json --shot s13 --strip 45.4 49.6
```

## Which file answers what

| Question | Open |
|---|---|
| What is told, and is it true? | `script.txt`, `facts.json` (two lines were corrected, one was cut; the old wording stands beside them) |
| When is each word spoken? | `timing.json`. Check the estimated word times by ear before animating |
| What happens in each shot? | `shots.json` |
| Where is every part at second 47.9? | `world.py`, class `Story`: mast, head, jack, tray, trolley, hook, floors, glass as functions of the film second |
| Where does the camera go? | `world.py`, `CAMERA`: one way per shot |
| How is the machine built? | `crane.py`: one function per part, sizes as named metres at the top |
| How is the city built? | `city.py` assembles buildings and streets from the Blender World kit |
| How should a shot look? | `stills/` |

To change something, start small: `LOW` and `HIGH` in `world.py` (height of the mast), the colours in `crane.Paint`, a line of `CAMERA`. A new voice needs a new `timing.json`; what hangs on `say(line, word)` moves with it. The shot borders in `shots.json` and the few plain numbers in `Story` have to be moved by hand.

## The order of the climb, as built

Tie the mast. Cage up. Hook brings the new piece to the tray. Hook takes a second piece as a weight and moves it out until the head is level. Bolts out. Jack: push, new hold, push. Piece rolls in. Head down onto it, upper bolts in. A finger's breadth up, tray out, down, lower bolts in. The head never turns while it is raised, the cab is empty, the jack's foot stands on a lug of the mast. Bolts turn by themselves here: on a site, people do that.

Drawn larger or simpler than real: the backward lean before the balance (1.3 degrees), the head falling over (a red ghost, never the real one), the speed, the size of the bolts.

## Scene notes

- The cage has an open side so the jack and tray are visible.
- The new mast section hangs from the hook until it reaches the tray. Its motion then follows the tray.
- The tower ties appear by shot as the narration introduces them.
- The descent cue in line 15 uses `part=.96`. For a word with two matches, `spoken` also accepts `occurrence=2`.
