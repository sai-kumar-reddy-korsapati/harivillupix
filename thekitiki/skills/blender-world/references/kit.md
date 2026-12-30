# The kit

`from kit import materials, light, camera, finish, timeline, ground, place, mesh, parts`

Metres, z up, the camera looks along +y. Colours are `'#rrggbb'` or linear `(r, g, b)`. `t` is always a **film second**. "frames" are frames of the current shot. Everything works without picture files.

Put `__thekitiki__ = True` at the top of helper files beside `world.py`. Blender reloads them on each build so a second build in the same process gets live materials.

## timeline: the film clock

| Call | Gives |
|---|---|
| `film(ctx)` | the clock; make it before anything that moves. `.second(frame)`, `.frame(second)`, `.samples()`, `.driver` (expression for Blender drivers) |
| `clock.camera(path([...]), watch=obj)` | the active camera on a path; warns above 40 degrees/s, above one target distance/s, and when `watch` leaves the picture |
| `path([(t, eye, target, lens_mm[, hold_s]), ...], sway=.001)` | smooth way that never swings past a key; `sway=0` for exact marks |
| `through((t, value), ...)` | a function of time with the same smoothness, for depths, levels, turns |
| `bake(owner, 'location', fn, clock=clock)` | keys any property from `fn(t)`, twice a frame, shutter margins included |
| `spoken(ctx, line, 'word', occurrence=2)` or `spoken(ctx, line, part=.5)` | film second of a word or a fraction of its line. Repeated words warn and use the first match by default |
| `drop(obj, t, height, cue='dust')` | falls from `height` above its pose, small bounce; returns the second it hits |
| `grow(obj, t0, t1, cue='dust')` | rises from its base; returns `t1` |
| `pour(obj, t0, t1, cue='splash')` | falling water; `obj` is an upright mesh from outlet to pool; returns the second it lands |
| `put(owner, 'hide_render', value)` | writes only what is new; use it in frame handlers |

`cue` is `'dust'`, `'splash'` or `None`: a few chips, enough from afar; for a hit near the lens pass `None` and build your own. `obj` stands in its final pose when you call.

## ground: earth cut open

The cut face is y = 0, you stand on the −y side. Numbers marked ƒ may be functions of `t`.

| Call | Gives |
|---|---|
| `block([(x, z), ...], depth=6, layers=(.11, .39, .23, .27), seed=1, back=15, surface='grass', clock=clock)` | the land; `depth` counts from the lowest point, `layers` are weights of topsoil, red fill, sand, rock; surface `grass stubble dry yard`; `compact=True` above about 30 m width |
| `land.height(x)` / `land.borders(x)` | z of the surface / of all five borders, top first: ask these, do not guess where the rock begins |
| `land.hole(x, radius ƒ, depth ƒ, wet=False)` | half a round well, open to the viewer; its floor stays above the block's base |
| `land.trench(left ƒ, right ƒ, depth ƒ, reach ƒ, wet=False)` | square pit, `reach` into +y |
| `land.crack([(x, z), ...], width=.16, reach=.5, water=True, to=x, start=t, speed=m/s)` | a real cleft in the rock with water in it; with `to` the water runs from both sides to that x from `start` on |
| `land.water((left, right), level ƒ, bottom=z, back=m)` | standing water, lit from within; hidden while `level` is under `bottom` |
| `land.wet([(x, z), ...], start=t, speed=m/s, width=.85)` | damp that spreads |
| `land.flow([(x, z), ...], start=t, speed=m/s, width=.18)` | running water with grains, on the way you give it |
| `land.roots(x, length=2, start=t, duration=3)` | roots that grow |

`land.obj` is the block, `land.detail` its gravel and plant edge. `ground.hole(land, …)`, `trench(land, …)`, `crack(land, …)` and `wet`, `flow`, `water`, `roots` exist as free functions too. `ground.Path(points).at(metres)` gives the point that far along a line.

## place: what stands around it

| Call | Gives |
|---|---|
| `country(land)` | the ground beside and behind the block, to the horizon |
| `hills(distance=420, height=70, arc=(-50, 50), kind='scrub')` | hills in two layers; `scrub forest rock`; arc in degrees, 0 = +y |
| `treeline((x, y, z), distance=(70, 120), arc=(-60, 60), count=40)` | belt of far trees |
| `tree(kind, (x, y, z), height=m, far=False)` | `palm fan_palm round airy giant wide tall bush`; far from the camera use `far=True` |
| `trees(kind, points, far=True, shadow=False)` | many copies of two trees |
| `grass(points, height=.35)` | single blades, for the metre next to the lens |

**Indoors** there is no ready room, and half of all subjects live in one. Build it before the subject: floor, back wall, one side wall with a window hole (`parts.block`), then `materials.paving('glazed')`, `plaster`, `wood`, `granite`, lit by `light.interior(windows=[...])`. Three things that belong there make it a kitchen, a bathroom or a workshop.

## light: call one, once

`azimuth`: 0 = sun beyond the scene, 90 = right, 180 = behind the camera. `height` in degrees. Every set-up also sets haze and exposure for `finish()`.

| Call | Gives |
|---|---|
| `morning(azimuth=-60, height=24)` | warm low sun, pale blue sky |
| `noon(140, 66)` | hard white sun, short shadows |
| `golden_hour(-28, 9)` | long shadows, amber air |
| `overcast(30, 55, dark=.35)` | rain sky, soft light |
| `night(25, 32, moon=1)` | moonlight; made to be lit by lamps you add |
| `interior(windows=[(x, y, z)], toward=…, room=(low, high))` | sun shafts through openings; `dust=0` is cheaper |
| `underground(lamps=[(x, y, z)], room=(low, high))` | no sky, warm lamps in dust |
| `studio(target=(0, 0, 1), size=3)` | dark backdrop, soft key, cool rims: to try out a single part, never for a film |
| `point_lamp(at, watts, color, radius, bulb=False, reach=None, shadow=True)` | bare lamp; `reach` and `shadow=False` save time |
| `spot_lamp(at, target, watts, angle=50)` · `area_lamp(at, target, (w, h), watts)` | aimed lamp · window light |
| `air_volume(low, high, density=.02)` | dusty air in a box. Slow |

## finish

`finish(exposure=0, bloom=.3, vignette=.28, haze=None, contrast=None, warm=None)`: last call of every scene; exposure in stops. Materials made after it get no haze. `add_haze()` alone puts only the air in.

## camera: moves inside a single shot

For a camera that runs through several shots use `clock.camera`. These run over the shot's frame range. `lens` is mm or `huge 18, wide 24, story 32, natural 45, portrait 70, detail 100`; `fstop=2` blurs.

`camera(eye, target, lens, fstop)` still · `move(eye, eye2, target, target2)` · `keys([(frame, eye, target), ...])` · `reveal(target, start, end)` near to far · `orbit(target, radius, height, azimuth=(a, b))` · `crane(base, target, low, high)` · `fly(points, targets)` · `follow(obj, offset)` · `into_cut(target, far, near, plane=handle)` opens a cutaway on the way in

`fit_distance(width_m, lens, fill=.8)` → metres to stand away · `in_safe_area(obj, frame)` → clear of edges, buttons and captions · `curves_of(obj)` → its animation curves

## materials

`paint(obj, material)` puts one on. `cutaway(objects, location, normal, cut='#c8452c')` slices objects at an endless plane: what lies on the side of `normal` vanishes, the cut shows in one colour. Give things real walls: an outer face and an inner one that looks inwards (`Soup.tube(..., inside=True)`); the cut colour is the back of the outer face. It returns the plane; move it to open the cut. To cut only a part of a thing, use two copies with two planes, one of them 4 % wider (see the pipe in the example).

| Family | Functions |
|---|---|
| Earth, stone | `soil(kind='red brown dry cracked rocky', wet=0)` `mud(shine)` `sand(wet)` `gravel(size)` `rock(moss, layers)` `granite(polish, wet)` `old_stone(kind='blocks carved floor plain', wet, soot)` |
| Built | `concrete(age, wet, forms)` `cast(color, stain, seams=m)` `plaster(color, age, ground=z)` `brick(kind='old block rubble')` `paving(kind='slate cobble sandstone stone marble terracotta glazed granite')` `asphalt(wet, worn)` `terracotta()` `pantiles(tile=(.2, .28))` `sheet_roof(rusty)` `thatch()` |
| Metal | `steel(rough, scratches)` `brushed(color)` `painted_metal(color, wear, dirt)` `enamel(color)` `rust()` `metal(kind='gold brass copper bronze silver iron', tarnish)` `molten(heat)` |
| Wood, plant, cloth | `wood(kind='planks teak painted plywood', along='z')` `bark()` `palm_bark()` `bamboo()` `bamboo_mat()` `leaf(color, wind=m)` `rope()` `cloth(color, kind='cotton silk brocade linen denim jute velvet leather')` `skin(tone)` |
| Clear, wet, soft | `water(color, ripple, flow=(x, y) m/s, clear, rain, foam, swell)` `glass(thin=True)` `pane(color)` `liquid(kind='milk curd honey oil ghee tea blood juice')` `plastic(color)` `rubber()` `paper()` |
| Showing | `glow(color, strength)` `xray(color)` see-through shell · `flow_glow(color, speed m/s, spacing)` pulses along local z |

Use `cast` for smooth concrete with pores and optional formwork seams, `brushed` for fine-grained stainless sheet, `enamel` for clear-coated paint, and `pane` for opaque reflective windows with mesh tint.

`wet`, `age`, `wear`, `dirt`, `polish` and `stain` run from 0 to 1. Surfaces are made in object space and in true metres: build things in their real size, or apply the scale.

`water`, `molten`, `leaf(wind=…)` and `flow_glow` move by the **shot's** frame, not by film seconds, so their ripples start again at each shot. At a join that runs on, set the driver of the node "Value" to `clock.driver`; `ground.water` and `ground.flow` do so by themselves.

**Scans, optional.** Set `THEKITIKI_ASSETS` to a folder with `surface/<name>/albedo.jpg`, `height.png` and `arm.jpg` (or `roughness.jpg`). Names, sizes and mean colours stand in `SCANS` in `kit/nodes.py`. Poly Haven and ambientCG have fitting CC0 surfaces. Without them each surface is noise in the scan's mean colour: right for middle distance, poor when it fills the picture.

## mesh: many small shapes in one object

`s = Soup()`, then `s.tube(path, radius, sides, mat)`, `s.ball(at, radius, squash, mat)`, `s.leaves(base, direction, length, width, shape='leaf blade strip flat heart round')`, `s.add(grid, mat)`, and `s.object(name, [materials])`. `path` is a list of points, `radius` one number or one per point, `mat` an index into the materials. `curve(points, n)` makes a smooth line through a few points. `nodes.py` is the short form for shader nodes that all surfaces are written in.

`Soup.tube` twists where its profile runs back on itself. Use `parts.lathe` for turned shapes.

## parts

Geometry helpers add to a `Soup` in metres. `mat` is a material slot index.

| Call | Gives |
|---|---|
| `beam(s, a, b, width=.1, height=None, mat=0)` | closed rectangular bar with small offsets to keep overlapping faces from flickering |
| `block(s, center, size, mat=0)` | one box with the same joint offsets as a beam |
| `boxes(s, center, size, mat=0, bottom=False)` | exact axis-aligned boxes in a batch, with optional bottom faces |
| `hexhead(s, at, axis=(0,-1,0), radius=.085, length=.07, mat=0)` | bolt head and washer along a unit axis |
| `lathe(s, [(y, radius), ...], sides=72, mat=0)` | shape turned around the y axis |
| `railing(s, points, height=1.1, mat=0, post_spacing=1.2)` | handrail, middle rail, posts and toe board |
| `truss(s, a, b, width, bays, chord=.12, web=.035, mat=0, up=(0,0,1), taper=1)` | square lattice with chord widths, brace radii and a taper ratio at the ends |
| `panes(s, a, b, z0, z1, n, floors, rng, mat, tilt=.004)` | grid of tinted windows between two xy points, with small offsets for varied reflections |
| `house(walls, details, (x,y), (w,d), floors, style, rng, back=True, balcony_mat=1)` | building with `piers`, `bands`, `balconies` or `glass` facade |
| `empty(name, parent=None, at=(0,0,0))` | transform with no mesh |
| `child(s, name, mats, parent, at=(0,0,0))` | mesh at a parent-relative location |
| `copy(obj, name, parent=None)` | new object with a fresh transform and shared mesh data |
| `span(a, b)` | location, Euler rotation (radians) and scale for a 1 m object pointing along +z |
| `line(name, material, radius=.018, start=a, end=b, clock=clock)` | straight rope. Endpoints can be points or functions of film seconds. Omit both for a 1 m rope along +z |

For `house`, pass separate wall and detail meshes. The detail slots are 0 for glass, 1 for trim and roof fixtures, 2 for alternate balcony fronts, 3 for roof surfacing and 4 for the rooftop tank. Set `back=False` to omit the +y windows.
