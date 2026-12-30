# SPDX-License-Identifier: GPL-3.0-or-later
"""Word timing shared by the scene clock and the shot plan."""
import re
import sys
from functools import lru_cache


@lru_cache(maxsize=128)
def _report_repeat(line, word, count, selector):
    print(f"Line {line} says {word!r} {count} times. Using the first. Set {selector} for the second.", file=sys.stderr)


def word_second(line, word, occurrence=None, *, selector="occurrence=2"):
    """Return the start in film seconds of a one-based word occurrence, or None if missing."""
    if occurrence is not None and (type(occurrence) is not int or occurrence < 1):
        raise ValueError("occurrence must be a positive integer")
    if not word:
        return None

    target = word.strip(" .,!?;:").casefold()
    times = [w["start"] for w in line.get("words", ()) if w["word"].strip(" .,!?;:").casefold() == target]
    if not times:
        text = line["text"]
        starts = [match.start() for match in re.finditer(r"\S+", text)
                  if match.group().strip(" .,!?;:").casefold() == target]
        if not starts and (at := text.find(word)) >= 0:
            starts = [at]
        duration = line["end"] - line["start"]
        times = [line["start"] + at / len(text) * duration for at in starts]

    if occurrence is None and len(times) > 1:
        _report_repeat(line.get("i", "?"), word, len(times), selector)
    index = (occurrence or 1) - 1
    return times[index] if index < len(times) else None
