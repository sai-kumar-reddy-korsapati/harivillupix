# SPDX-License-Identifier: GPL-3.0-or-later
"""What is still open in a film's review.json? Plain Python 3.9+.

  python status.py films/crane/review.json

Refuses what cannot be true: a fault called repaired without a picture of it afterwards, or a proof older than the film.
Exit code: 0 only notes are open and nothing is wrong, 3 otherwise, 1 the file cannot be read.
"""
import json
import sys
from pathlib import Path

WORDS = {"bad": ("stop", "fix", "note"), "state": ("open", "repaired", "accepted")}


def look(path):
    data, home, out = json.loads(path.read_text(encoding="utf-8")), path.resolve().parent, []
    film, seen = home / data["film"], set()
    if not film.is_file():
        out.append(f"the film {data['film']} is not in {home}")
    for p in data["problems"]:
        name = f"{p.get('id', '?')} at {p.get('from', '?')} s"
        lacks = [k for k in ("id", "from", "to", "where", "what", "bad", "step", "confirmed", "state") if k not in p]
        if lacks:
            out.append(f"{name}: lacks {', '.join(lacks)}")
            continue
        if p["id"] in seen:
            out.append(f"{name}: this id is used twice")
        seen.add(p["id"])
        out += [f"{name}: {k} is {p[k]!r}; it must be one of {', '.join(w)}" for k, w in WORDS.items() if p[k] not in w]
        if p["state"] == "repaired":
            proof = home / p["proof"] if p.get("proof") else None
            if not proof or not proof.is_file():
                out.append(f"{name}: called repaired, but there is no picture of it afterwards (proof)")
            elif film.is_file() and proof.stat().st_mtime < film.stat().st_mtime:
                out.append(f"{name}: its proof is older than {data['film']}; look at that second again")
        elif p["state"] == "open":
            out.append(f"{name}: open ({p['bad']}, {p['step']}{'' if p['confirmed'] else ', not confirmed'}): {p['what']}")
    return data, out


def main():
    if len(sys.argv) != 2 or sys.argv[1] in ("-h", "--help"):
        print(__doc__)
        return 0 if len(sys.argv) == 2 else 1
    path = Path(sys.argv[1])
    try:
        data, out = look(path)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
        print(f"{path} cannot be used as review.json ({type(e).__name__}: {e})")
        return 1
    print("\n".join(out) if out else "nothing open")
    count = {s: sum(p.get("state") == s for p in data["problems"]) for s in WORDS["state"]}
    print(", ".join(f"{n} {s}" for s, n in count.items()))
    return 3 if any(": open (note" not in line for line in out) else 0


if __name__ == "__main__":
    sys.exit(main())
