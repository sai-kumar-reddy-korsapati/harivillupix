---
name: blender-world
description: Builds and animates the 3D world of an upright explainer video in Blender by Python script, without opening Blender. Includes materials, lights, cameras, a film clock, construction parts, terrain cutaways, water and vegetation, a render script for previews and numbered frames, and a check for jumps between shots. Use when someone wants a 3D explainer, a cutaway or cross-section animation, a "how it works" reel or short, a Blender scene made by code, or when shots of such a film flicker, jump or look like plastic toys.
license: GPL-3.0-or-later
compatibility: Requires Blender 5. Renders with EEVEE or CPU Cycles.
---

# Blender world

Commands start at the repository root. For installed skills, use the installed path to each `scripts/` folder. Keep `films/x` in your working folder and replace `x` with the film name. On Windows use `py` for `python3`.

**In:** what happens in the film and when: a shot list, and the voice timing if there is a voice.
**Out:** one scene file for the whole film, and pictures `f000001.png …` numbered by film frame.

Everything rests on one decision: **the world is a function of film seconds.** One scene file builds the whole place; depth, level, camera and light are worked out from the second in the film, never from "where it was one frame ago". So any stretch can be drawn alone, drawn again, or drawn in another order, and neighbouring shots still agree.

## Files

| File | Read it when |
|---|---|
| `references/look.jpg` | first, before you model anything: this is what a film looks like |
| `examples/borewell.py` | a whole shot in the pattern below; copy it |
| `references/kit.md` | before you model anything: every function, its call, its units |
| `references/shot-plan.md` | you write or receive a shot list |
| `references/pitfalls.md` | before the first render, and when a picture is wrong |
| `scripts/launch.py` | never needs reading; it finds Blender and runs the other scripts |
| `examples/tower-crane/` in [The Kitiki repository](https://github.com/aisarva-labs/thekitiki) | the subject is a machine, a building or a city: a whole film in 21 shots. Not on this disk? Fetch it |

## The look

Open `references/look.jpg`: eight frames, all made with this kit. Hold every still of your own beside it. What they share:

- **A place first.** A field, a building site, a street, a kitchen: a floor or ground, something behind it, sky or a window, one sun. The subject stands there in its true size and is cut open there. Small things have a place too: a pressure cooker stands on a stove, by a tiled wall, beside a window, and from there the camera goes into its lid.
- **Matter.** Soil, concrete, worn paint, wet rock, shadows that touch the ground, air that gets paler with distance.
- **The cause is a thing that moves:** water, a jack, a rope, chips of rock, a cloud of steam. Never dots, arrows or a glowing symbol in its place.
- **Nothing is written in the picture.** No heading, no label, no frame, no step number. The spoken words come later, from the skill film-build.

An object in front of a colour gradient with a heading above it is a slide, not a shot. If your first still looks like that, build the place before anything else.

Only run `run_scene` or `joints` on Python code you trust. Even `--build-only` runs that code with your account’s permissions.

## Order of work

1. **Shot list.** Write `shots.json` with `waits_for` in every shot. Once the scene file exists, run `python3 skills/blender-world/scripts/plan.py films/x/shots.json`. A shot after which the viewer waits for nothing only illustrates a sentence: change it now, when it costs one line.
2. **Numbers before geometry.** List the parts in metres: where each begins and ends, what it is fastened to. Put them as names at the top of the scene file. A wrong number costs one line here and a rebuild later.
3. **State as functions.** `depth(t)`, `level(t)`, `turns(t)` with `timeline.through(...)`, hung on the seconds at which words are spoken (`timeline.spoken`). A typed second is wrong as soon as the voice is recorded again.
4. **Rough world, whole length.** Plain shapes, final light, final camera way. Draw a strip of every shot. Order, framing and timing are settled here, before any surface is made beautiful.
5. **The one thing only this film has** gets most of the remaining time. Ground, sky, plants and metal come from the kit as they are.
6. **Joints.** `python3 skills/blender-world/scripts/launch.py joints films/x/shots.json` must report no jump.
7. **Full size.** One picture at 1080x1920, looked at in four places at 100 %: the main thing, an edge where two things touch, the ground in front, the farthest thing. Then the range.

## Start a scene

Save this as `films/x/world.py`. The first two commands below run without a shot list.

```python
from kit import ground, light, materials, place
from kit.timeline import film, path, through, spoken, drop
from kit.finish import finish

def build(ctx):
    clock = film(ctx)                      # first: everything that moves asks it for the time
    hit = 3.0                              # use spoken(ctx, 3, "crack") with timed line 3
    depth = through((0, 1.3), (hit, 6.6), (hit + .4, 6.9))
    land = ground.block([(-12, 0), (12, .2)], 10, clock=clock)
    land.hole(0, radius=.2, depth=depth, wet=True)
    place.country(land); place.hills()     # a cut before an empty sky reads as a toy
    light.morning(azimuth=-126, height=38) # exactly one set-up
    clock.camera(path([(0, (2, -10, 2), (0, 0, 0), 45), (hit, (1, -7, -5), (0, 0, -6), 45)]))
    finish()                               # last: air, colour, bloom
```

- The file starts from an empty scene and must work for **any** `ctx.start`; it is called once per shot.
- Same seeds and same names in every shot. Things that come and go on purpose (sparks, crumbs) get `o["loose"] = True`, so the joint check leaves them out.
- Leave engine, samples, size, motion blur and frame range alone: `run_scene.py` sets them.
- Animate with `timeline.bake(owner, "location", fn, clock=clock)`. It keys twice a frame and past both ends of the shot, because the shutter looks there.
- For things that fall, rise or pour, `drop`, `grow` and `pour` return the second of impact. Hang the next event on that number.

## Look at it

For the last two commands, use the three-shot example in `references/shot-plan.md`. Ranges use shot frames, strips use film seconds.

```sh
python3 skills/blender-world/scripts/launch.py run_scene films/x/world.py  --seconds 6 --build-only          # errors, in seconds
python3 skills/blender-world/scripts/launch.py run_scene films/x/world.py  --seconds 6 --frames 1,72,144     # single pictures, 540x960
python3 skills/blender-world/scripts/launch.py run_scene films/x/shots.json --shot s02 --strip 3.0 3.9       # six pictures a second on one sheet
python3 skills/blender-world/scripts/launch.py run_scene films/x/shots.json --shot s02 --range 1 48 --size full   # the real thing; goes on where it stopped
```

Several frames in one call: Blender and its surfaces start only once. Use single pictures for matter and light, strips for everything that moves; a fault that lasts three frames is never in the picture you happened to choose. Batch repairs before drawing another preview.

Open every picture. Then ask, in this order:

1. **Frame 1 without sound:** what is *happening*? If the answer is only the name of a thing, start later in the action.
2. Does the picture say the same as the line spoken on it? Check above all the words *not, nothing, dark, empty, alone*: what is said to be unseen must not be seen.
3. Where two things should touch, ask the scene for the distance. More than 5 mm apart or sunk in is a fault, whatever the picture looks like.
4. What stands still although it should answer? A stop shakes a rope, water runs on, dust stays in the air.
5. What gives it away as computer-made: one flat colour, a pattern seen twice, a bare plane behind the subject? Repair the worst three, not the easy ones.

At most three rounds on one fault. If it is still there, change the camera or the shot.

## It is good when

- `plan.py` and `joints` report no problems;
- the strips of the whole film, read without sound, tell what happens and why;
- the world never got poorer: what was built is still there in the last picture;
- the main thing is found within a second in a picture as small as a phone shows it;
- you have opened pictures of the *final* files, at full size, from every shot.

A green check is a floor, not a review: the joint check knows nothing of light, surfaces or the order of events.

## Cost

Draw one frame of the slowest shot at full size before the whole range, and multiply. When it is too slow, find out why instead of guessing: draw the same frame again and again with one thing less (blur, ray tracing, shadows, each heavy object, one grey surface everywhere) and take away what is dear and unseen. `references/pitfalls.md` lists common render costs.

On CPU, time a frame from your own scene before estimating the full render. Try `--samples 4` for previews.
