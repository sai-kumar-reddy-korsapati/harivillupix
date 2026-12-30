#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Check script.txt and facts.json of one film before a voice is made.

  python check_script.py films/crane                       form, length, claims
  python check_script.py films/crane --wps 3.18             with the speaker's measured pace
  python check_script.py films/crane --timing old/timing.json   pace taken from an earlier film of the same voice
  python check_script.py films/crane --since films/crane/story/checked.txt
                                                           which lines changed since the fact check
  python check_script.py films/crane --against other.txt   runs of words shared with somebody else's text

It counts; it does not know whether a claim is true or a story is good.
Exit: 0 no problem, 1 problems, 2 could not check.
"""
import argparse
import datetime
import difflib
import json
import os
import re
import sys
import unicodedata
from pathlib import Path

GUESS_WORDS, GUESS_SIGNS = 2.5, 4.5  # per second, only used when no pace is given, and then reported as a guess
LABEL = re.compile(r"^(narrator|voice ?over|vo|voice|scene|shot|hook|title|intro|outro|line|music|sfx)\s*\d*\s*[:\-–]", re.I)
MARKUP = re.compile(r"^(#|[-*•>]\s|\d+[.)]\s|\*\*)|\[[^\]]*\]|\([^)]*\)|\*\*")
MIDDLE_STOP = re.compile(r"[.!?।॥؟۔]['\"”’»)]*\s+\S|[。！？].*\S")


def stop(text):
    print(text, file=sys.stderr)
    sys.exit(2)


def read(path):
    try:
        return Path(path).read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        stop(f"{path} is missing.")
    except (UnicodeDecodeError, OSError) as e:
        stop(f"{path} cannot be read ({e}). Save it as UTF-8 text.")


def read_json(path):
    try:
        return json.loads(read(path))
    except json.JSONDecodeError as e:
        stop(f"{path} is not valid JSON: line {e.lineno}, {e.msg}.")


def unspaced(ch):
    """Letters of scripts that put no space between words: Thai, Lao, Burmese, Khmer, Japanese, Chinese."""
    c = ord(ch)
    return (0x0E00 <= c < 0x0F00 or 0x1000 <= c < 0x10A0 or 0x1780 <= c < 0x1800
            or 0x3040 <= c < 0x3100 or 0x3400 <= c < 0xA000 or 0x20000 <= c < 0x32000)


def units(text):
    """Words, lower case, without punctuation. In scripts without spaces every base letter is one unit."""
    out, word = [], ""
    for ch in unicodedata.normalize("NFC", text).casefold():
        kind = unicodedata.category(ch)
        if unspaced(ch) and kind[0] in "LN":
            if word:
                out.append(word)
                word = ""
            out.append(ch)
        elif kind[0] in "LMN":
            if kind[0] == "M" and not word and out:
                out[-1] += ch
            else:
                word += ch
        elif ch in "'’\u200c\u200d":
            continue
        elif word:
            out.append(word)
            word = ""
    return out + [word] if word else out


def same(a, b):
    return units(a) == units(b)


def pace(args, by_sign):
    if args.wps:
        return args.wps, "given"
    if args.timing:
        data = read_json(args.timing)
        try:
            lines = data["lines"]
            seconds = lines[-1]["end"] - lines[0]["start"]
            count = sum(len(units(x["text"])) for x in lines)
            if seconds > 0 and count:
                return count / seconds, "measured"
        except (KeyError, IndexError, TypeError):
            pass
        stop(f"{args.timing} has no lines with text, start and end. Give --wps instead.")
    return (GUESS_SIGNS if by_sign else GUESS_WORDS), "GUESS"


def check_form(lines, raw, bad, note):
    blank = [i for i, x in enumerate(raw.rstrip("\n").split("\n"), 1) if not x.strip()]
    if blank:
        bad.append(f"empty line {', '.join(map(str, blank))} of the file: take it out, line numbers must fit facts.json")
    for i, line in enumerate(lines, 1):
        if MARKUP.search(line) or LABEL.search(line):
            bad.append(f"line {i}: heading, number, bracket or direction; only words that are spoken belong here: {line[:70]}")
        if any(unicodedata.category(c) == "Nd" for c in line):
            note.append(f"line {i}: digits; write the number the way it is spoken: {line[:70]}")
        if MIDDLE_STOP.search(line):
            note.append(f"line {i}: looks like two sentences; one per line: {line[:70]}")


def check_length(lines, args, target, bad, note):
    per_line = [len(units(x)) for x in lines]
    by_sign = sum(unspaced(c) for x in lines for c in x) > sum(len(x) for x in lines) * .3
    rate, how = pace(args, by_sign)
    unit = "signs" if by_sign else "words"
    total = sum(per_line) / rate
    print(f"{len(lines)} lines, {sum(per_line)} {unit}, about {total:.0f} s at {rate:.2f} {unit} a second ({how})")
    into = note if how == "GUESS" else bad  # a guessed pace may warn, not refuse
    for i, n in enumerate(per_line, 1):
        if n / rate > args.breath:
            into.append(f"line {i}: about {n / rate:.1f} s in one breath (limit {args.breath:g}): {lines[i - 1][:70]}")
    if target and abs(total - target) > target * .15:
        into.append(f"about {total:.0f} s, asked for {target:g} s")


def check_facts(lines, facts, bad, note):
    claims = facts.get("claims") if isinstance(facts, dict) else None
    if not isinstance(claims, list) or not claims:
        bad.append("facts.json has no claims: the fact check has not been done")
        return
    seen, count = set(), {"ok": 0, "fixed": 0, "cut": 0}
    for n, c in enumerate(claims, 1):
        if not isinstance(c, dict):
            bad.append(f"claim {n}: not an object")
            continue
        name = f"claim {n} ({str(c.get('claim', '')).strip()[:50] or 'no text'})"
        verdict, line = c.get("verdict"), c.get("line")
        if verdict not in count:
            bad.append(f"{name}: verdict is {verdict!r}, must be ok, fixed or cut")
            continue
        count[verdict] += 1
        before = str(c.get("before") or "").strip()
        if verdict == "cut":
            if not before:
                bad.append(f"{name}: cut, but \"before\" does not say which line went out")
        else:
            if not re.match(r"https?://[^\s/]+\.[^\s/]+", str(c.get("source") or "")):
                bad.append(f"{name}: no source; give the address of the page that was opened")
            if not str(c.get("says") or "").strip():
                bad.append(f"{name}: \"says\" is empty; write what the page says")
            if type(line) is not int or not 1 <= line <= len(lines):
                bad.append(f"{name}: line {line!r} is not in the script (1 to {len(lines)})")
            else:
                seen.add(line)
        if before and any(same(before, x) for x in lines):
            bad.append(f"{name}: {verdict}, but the old line still stands in the script: {before[:60]}")
        if verdict == "fixed":
            after = str(c.get("after") or "").strip()
            if not before:
                bad.append(f"{name}: fixed, but \"before\" (the old line) is missing")
            if not after:
                bad.append(f"{name}: no \"after\" (the new line), so nobody can see that it reached the script")
            elif not any(same(after, x) for x in lines):
                bad.append(f"{name}: the new text is not in the script: {after[:60]}")
            elif type(line) is int and 1 <= line <= len(lines) and not same(after, lines[line - 1]):
                bad.append(f"{name}: the new text stands in the script, but not in line {line}")
        try:
            datetime.date.fromisoformat(str(c.get("checked")))
        except ValueError:
            bad.append(f"{name}: \"checked\" is {c.get('checked')!r}, must be a date like 2026-01-31")
    print(f"{len(claims)} claims: {count['ok']} ok, {count['fixed']} fixed, {count['cut']} cut")
    for i in range(1, len(lines) + 1):
        if i not in seen:
            note.append(f"line {i}: no claim. Right only if it states nothing about the real world: {lines[i - 1][:70]}")


def since(lines, old, folder, renumber):
    """Lines that differ from the checked version, and where the untouched ones went."""
    where, changed = {}, []
    for tag, a, b, c, d in difflib.SequenceMatcher(None, old, lines, autojunk=False).get_opcodes():
        if tag == "equal" or (tag == "replace" and b - a == d - c):
            where.update({a + k + 1: c + k + 1 for k in range(b - a)})
        if tag != "equal":
            changed += range(c + 1, d + 1)
            for k in range(a, b):
                print(f"- was {k + 1}: {old[k]}")
            for k in range(c, d):
                print(f"+ now {k + 1}: {lines[k]}")
    if not changed and len(old) == len(lines):
        print("nothing changed since the fact check")
        return
    print("changed lines: " + (", ".join(map(str, changed)) or "none, only lines taken out"))
    if not renumber:
        return
    path = folder / "facts.json"
    facts = read_json(path)
    lost = []
    for n, c in enumerate(facts.get("claims", []), 1):
        if c.get("verdict") == "cut":
            continue
        if c.get("line") in where:
            c["line"] = where[c["line"]]
        else:
            lost.append(n)
    part = path.with_name("facts.json.part")
    part.write_text(json.dumps(facts, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    os.replace(part, path)
    print("facts.json renumbered; do this once per change." + (f" Set the line of claim {', '.join(map(str, lost))} by hand." if lost else ""))


def against(lines, other, run):
    """Runs of the same words in both texts, longest first."""
    mine = [(w, i) for i, x in enumerate(lines, 1) for w in units(x)]
    words, theirs = [w for w, _ in mine], units(other)
    starts = {}
    for j in range(len(theirs) - run + 1):
        starts.setdefault(tuple(theirs[j:j + run]), []).append(j)
    found, i = [], 0
    while i <= len(words) - run:
        best = 0
        for j in starts.get(tuple(words[i:i + run]), []):
            n = run
            while i + n < len(words) and j + n < len(theirs) and words[i + n] == theirs[j + n]:
                n += 1
            best = max(best, n)
        if best:
            found.append((best, mine[i][1], " ".join(words[i:i + best])))
        i += best or 1
    return sorted(found, reverse=True)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("film", type=Path, help="the film folder with script.txt, facts.json and, if there is one, brief.json")
    p.add_argument("--wps", type=float, help="words a second of this speaker (signs a second in scripts without spaces)")
    p.add_argument("--timing", help="timing.json of an earlier film with the same voice; the pace is measured from it")
    p.add_argument("--seconds", type=float, help="wished length; default: seconds in brief.json")
    p.add_argument("--breath", type=float, default=8.0, help="longest line in seconds (default 8)")
    p.add_argument("--no-facts", action="store_true", help="before the fact check: look at the script only")
    p.add_argument("--since", metavar="FILE", help="the script as it was fact-checked; show what changed, then stop")
    p.add_argument("--renumber", action="store_true", help="with --since: move the line numbers in facts.json along")
    p.add_argument("--against", metavar="FILE", help="a text by somebody else; show shared runs of words, then stop")
    p.add_argument("--run", type=int, help="shortest run to show (default 6 words, 12 signs in scripts without spaces)")
    args = p.parse_args()
    if any(x is not None and x <= 0 for x in (args.wps, args.seconds, args.breath, args.run)):
        stop("--wps, --seconds, --breath and --run must be above 0.")

    raw = read(args.film / "script.txt")
    lines = [x.strip() for x in raw.splitlines() if x.strip()]
    if not lines:
        stop("script.txt is empty.")
    if args.since:
        since(lines, [x.strip() for x in read(args.since).splitlines() if x.strip()], args.film, args.renumber)
        return 0
    if args.against:
        text = read(args.against)
        signs = sum(map(unspaced, text)) > len(text) * .3
        run = args.run or (12 if signs else 6)
        found = against(lines, text, run)
        for n, i, words in found:
            print(f"line {i}: {n} in a row: {words}")
        print(f"{len(found)} shared runs of {run} or more. A translated sentence cannot be found this way.")
        return 1 if found else 0

    brief = read_json(args.film / "brief.json") if (args.film / "brief.json").exists() else {}
    target = args.seconds or (brief.get("seconds") if isinstance(brief, dict) else None)
    if target is not None and (isinstance(target, bool) or not isinstance(target, (int, float)) or target <= 0):
        stop(f"seconds in brief.json is {target!r}; it must be a number above 0.")
    bad, note = [], []
    check_form(lines, raw, bad, note)
    check_length(lines, args, target, bad, note)
    if not args.no_facts:
        check_facts(lines, read_json(args.film / "facts.json"), bad, note)
    for x in bad:
        print("PROBLEM  " + x)
    for x in note:
        print("look     " + x)
    print(f"{len(bad)} problems, {len(note)} to look at")
    return 1 if bad else 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):  # Windows consoles are often not UTF-8
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
