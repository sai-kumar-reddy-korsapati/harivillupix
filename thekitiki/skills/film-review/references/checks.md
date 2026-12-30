# What the machine checks know

Measured on our own upright 3D films (24 pictures a second): planted faults in 32 seconds of each of three films, and false alarms on 34 rough cuts at 540x960, 43 minutes in all (pictures only), and on 17 finished films with sound. Other kinds of film (filmed by hand, drawn, lying) are untested: expect other false alarms there. Planted flash, half a second of black, one second frozen, two seconds repeated, voice 0.4 s late (with `voice.wav`), no sound: 18 of 18 found. Of 24 further faults 21 were found; the misses stand in the table.

| Check | Named when | Where the limit comes from | False alarms, blind spots |
|---|---|---|---|
| `pop` | a patch of 1/144 of the picture jumps by 60 of 255 in red, green or blue for one or two pictures and back, while the rest and the place itself are calm; or the whole picture jumps and comes back | measured | 15 named on the 34 cuts: 3 were real (a caption that jumped, something yellow across the lens, a floor that changed colour), 12 were a hand leaving fast, a lamp going on, a passing window shadow or a rolling number. In a finished film: a load that dropped out of the picture fast. Missed: a coloured patch planted in a quick camera move, and a thing that appears and stays |
| `black`, `blank` | the whole picture is one tone (14 of 255 from darkest to brightest), even for one picture | chosen | none on 34 cuts. A fade through black is named too: accept it if meant |
| `dark` | for 0.4 s more than 60 % of the picture is under 40 of 255; `fix` above 90 %, else `note` | measured on few films: the second at which viewers of ours dropped out had 99 %, films that did well 0 to 6 % | 16 of the 34 cuts had such a stretch, mostly night scenes; 6 stretches in all were above 90 %. One bright, clear thing in a dark picture is fine; nothing to look at is a fault |
| `dark film` | mean brightness under 80, or more than 15 % of the seconds under 50 | measured on four films: three that did well had 108 to 127, one that lost had 59 with 47 % dark seconds | a `note`: it says "look on a phone by day", nothing more |
| `nothing to see` | for 0.4 s fewer than 20 % of the patches show anything | measured on the same few | a `note`. Named a small boat on a wide sea, which was good |
| `frozen` | nothing visible changes for 0.9 s | measured | none on 34 cuts. A meant still picture is named |
| `repeated` | a second or more of pictures that were shown before, matched much closer than what moves in between | planted faults only | none on 34 cuts. The same place seen again with other movement is not named |
| `no sound` | no track, a silent track, or digital silence for 0.4 s; `stop` when a line should be heard there | chosen | none on 17 films. A cut without any sound under the voice is silent in every pause; only holes inside a line are named then |
| `voice` | with `voice.wav`: more than 0.12 s off, measured in windows of 5 s | measured | none on 17 films; a planted 0.40 s was read as 0.40. From `timing.json` alone it is rough (limit 0.25 s): it found the same delay in one of three films and said for the others that it could not tell |
| `loudness` | more than 2 LUFS from -14; a true peak above -0.1 dB is a `note` | chosen: what phone platforms commonly play at | says nothing about whether the voice is clear over the music |
| `length` | the number of pictures is not `seconds` times the frame rate (more than one picture off) | arithmetic | a wrong `timing.json` is named as well |

Not checked by machine at all: spelling, captions, whether words are swallowed, whether a sound fits, jerky movement, anything about meaning.

A film whose every picture stands twice (a preview at half the rate) is recognised; two-picture pops are then left out, and `not_checked` says so.

`checks.json` has `found` (fields as in `review.json`, plus `check`) and `not_checked`. Copy a finding into `review.json` after you have looked at it; those with `"confirmed": true` are measured and need no look. The first run reads the whole film twice: about 20 seconds of computing for 90 seconds at 1080x1920, several minutes on a busy machine.
