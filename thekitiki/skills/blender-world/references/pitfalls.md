# Blender troubleshooting

## Things that flicker, pop or jump

| Symptom | Cause | Cure |
|---|---|---|
| Stripes or a triangle flash on a surface | two faces at the same height; the picture shows now one, now the other | let one lie 12 mm behind the other |
| Road markings or thin layers blink from afar | too little depth precision | lift them 3 cm, and move the near clip as far out as the scene allows: about 2 m in wide views |
| A whole plain changes between sun and shade from frame to frame | very large ground or hills shade themselves | `visible_shadow = False` on big ground and far hills |
| Pieces of shadow are missing, others in every frame | shadow store too small; with one blur step Blender does not even warn | keep `shadow_pool_size` at 512 MB. |
| An object is there in one frame and gone in another, although it is where it should be | a copy lies in exactly the same place and one of the two is transparent there: the ray passes both | make one 4 % wider or move it 5 mm |
| A thing spins the long way round for one frame | two quaternions with opposite signs in neighbouring keys | negate the new one when its dot product with the last is below 0 (the kit's cameras do) |
| A ghost of an object between two places | it jumps within the shutter | size 0 or hidden before it goes back, then let it appear; see `spray` in the example |
| Something shows for one frame at a swap | the new object is switched on a frame before the old one goes | key both on the same frame, look at the strip |
| A leaf or wire flashes across the picture | mesh too close to the camera's way | nothing within 0.36 m of the path |
| Ripples or wind start again at a shot | the surface counts the shot's frames | drive it by `clock.driver` |

## Blender stops or gets slow

| Symptom | Cause | Cure |
|---|---|---|
| Blender dies now and then in a long render with a frame handler | writing `hide_render`, `scene.camera`, exposure or blur settings makes it copy the scene, even when the value is the same | bake keys instead of a handler, or write with `timeline.put` |
| Moving objects take twice the time to draw | two motion-blur steps evaluate everything again | use one step for previews |
| Reflections and bounce light are dear | they are traced at full resolution | `run_scene.py` uses half resolution when the EEVEE setting would otherwise use full resolution |
| The first picture takes far longer than the rest | Blender compiles materials | several frames in one call; never judge the cost by the first frame |
| The whole computer slows down | one Blender beyond about 6 GB on a machine with 32 | light trees (`far=True`) at a distance, build nothing that is neither seen nor throws a shadow, one Blender at a time |

## Light

| Symptom | Cause | Cure |
|---|---|---|
| A hard line across a person or wall, black behind it | an area lamp is a plane and lights one side only | nobody stands on or crosses that plane; lamps that shine up lie on the floor |
| Night looks like day with a black sky | ground lit evenly, trees glowing | dark ground that shines only under a lamp; trees and hills as black edges before a slightly lighter sky; thin blue light from one side; one warm lamp as the reason for the picture |
| A dark stretch loses the viewer | nothing the eye can hold | light a visible subject or edge |
| Puddles at night turn into flat olive patches | they mirror lamps and a bright horizon | leave them out or make them dark |

## It looks like a toy

| Symptom | Cause | Cure |
|---|---|---|
| The cutaway looks like a box model | empty surroundings | add buildings or terrain to give the cutaway scale |
| Parts seem to come from different boxes | each scene has its own model | one world at true size, several cameras |
| Nobody understands a block, arc or arrow | it is explained by nothing in the picture | take it out, or show the real thing |
| Granite looks like a kitchen counter | its grain is 6 mm, made for middle distance | a scan (`THEKITIKI_ASSETS`), chipped edges and dust when stone fills a third of the picture |
| Two coupled things slide apart by a hand's breadth | each has its own keys | one parent and one coupling that can be seen |
| New paint looks rusted through | `painted_metal` wears its edges, and a sheet thinner than 5 cm is all edge | `wear` below .05 on thin walls |
| Water drawn as a band on the cut face looks like toothpaste | it lies before the ground, with even edges | `land.crack(..., to=x)`: the water lies in the cleft, dark air above it; keep `land.flow` for seepage seen from afar |
| A turning shaft seems to stand still | round and even, so no mark moves | a weld, a stripe, a bolt |
| Poured or spilled water shoots out like from a hose | only every full second was looked at | look at every frame of that second |
| The picture says the opposite of the line | "he sees nothing" over a street seen in full | read each line against its picture |

## Limits of the checks

- `joints` compares places, turns and sizes. Inspect the rendered shot for visibility changes and event order.
- `land.flow` draws water where you tell it to. Whether water would go there is for you to find out.
- Compare a representative frame in both engines if you preview in Cycles and render the final film in EEVEE.
