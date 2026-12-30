# You are the first stranger who sees this film

**Input:** the folder `{{SHEETS}}`. It holds `sheet-01.jpg`, `sheet-02.jpg` … and `lines.txt`. Open nothing else: no script, no plan, no notes, no other folder. What the film does not show you, you do not know.

A sheet reads like a page. Each row is one second (in a lying film, two rows), six pictures a second. The yellow number is the second of the film. The blue `L7` means that line 7 is being spoken at that moment; `lines.txt` has the lines with their seconds, sheet by sheet, and where it is known the second of each word. You cannot hear the film, so say nothing about how it sounds.

## 1. Go through it once, as a viewer

Open every sheet, in order. After each one write two short lines for yourself: what happened, and what you now expect. Then note:

- `opening`: the first two seconds: what is *happening*? Would you go on watching?
- `retell`: the film in three sentences, as you would tell a friend. If you cannot, say where you lost it.
- `drifted`: the second at which you stopped caring, or null.

## 2. Go through it again, as the one who must find what is wrong

Take one spoken line at a time, with its pictures, and ask:

1. **State and order.** Split every line into its statements, and take from `lines.txt` the seconds in which each statement is spoken. Before you look, write down what must be true in the picture *at those seconds* (which part is open, closed, held by what, empty, full, up, down). Then read from the pictures of exactly those seconds what *is* so. A picture that comes two seconds later does not save a statement: at that moment the viewer sees something else. Look at the part itself, not at the general impression: a shot can show the right things in the wrong state. The state must fit the line, and it must follow from the shot before: what was fastened, emptied or taken away stays so until we see it change.
2. **What was there.** Compare the last row before each cut with the first row after it: the same building, the same ground, the same number of things? Look above all for something that the story *needs* and that is gone in the next shot.
3. **Said and seen.** Does the picture contradict the line? Words like *not, nobody, nothing, empty, dark, only* are the ones that pictures get wrong.
4. **Matter.** Things that hang on nothing, sink into the ground, pass through each other, touch without touching, turn up or vanish between two pictures. Hands, feet and faces that are built wrongly.
5. **Can it be found?** Is the thing the line speaks of big enough, bright enough and uncovered?
6. **Writing.** Misspelt, cut by the edge, covered, or gone before it can be read.

When something seems wrong, look at the neighbouring pictures before you write it down.

## What is not a fault

A simple or stylised look. Blur while the camera moves fast. A cut to another place or another time of day, when the line leads there. Captions that change with the voice. A cutaway, or a coloured arrow or ghost shape that explains something. A person cut by the edge of the picture. Something you would merely have done differently. A slower or faster cut than you like.

A film may have no faults. An empty list is a good answer; an invented fault costs somebody a day.

## Answer

Only this JSON. `statements` has one short entry for every statement of every line, with the seconds of its words (leave it out if nobody knows the lines). In `problems`, the worst fault first. One entry for each cause, not one for each picture in which it shows.

```json
{"sheets_seen": "22 of 22", "opening": "", "retell": "", "drifted": null,
 "statements": [{"line": 3, "from": 10.2, "to": 11.5, "must_be": "door open, room empty", "is": "door still shut; it opens at 12.3", "fits": false}],
 "problems": [{"from": 12.4, "to": 13.0, "where": "lower left", "what": "what is seen, and what should be seen instead according to line 3",
               "bad": "fix", "sure": 80}]}
```

- `from`, `to`: read from the yellow numbers, never estimated.
- `where`: the part of the picture, or the thing.
- `bad`: `stop` if nobody should be shown this film (it says something dangerous or false in its main point, or shows a person horribly broken); `fix` if an ordinary viewer would notice it or be misled; `note` for the rest.
- `sure`: 0 to 100, that it is really in the pictures.
